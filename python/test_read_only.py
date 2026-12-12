import contextlib
import io
import json
import os
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from googleapiclient.discovery import build
from googleapiclient.http import HttpMockSequence
from oauthlib.oauth2 import AccessDeniedError

import list_broadcasts
import my_uploads
import quickstart
import search
import youtube_read_only


class ReadOnlySamplesTest(unittest.TestCase):
  def test_desktop_callback_uses_loopback_and_read_only_scope(self):
    with patch.object(youtube_read_only, 'InstalledAppFlow') as flow, patch.object(youtube_read_only, 'build'):
      my_uploads.get_authenticated_service('client.json')
    flow.from_client_secrets_file.assert_called_once_with(
        'client.json', ['https://www.googleapis.com/auth/youtube.readonly'])
    flow.from_client_secrets_file.return_value.run_local_server.assert_called_once_with(
        host='127.0.0.1', port=0)

  def test_missing_channel(self):
    service = Mock()
    service.channels.return_value.list.return_value.execute.return_value = {}
    self.assertIsNone(my_uploads.get_my_uploads_list(service))

  def test_uploads_follow_pages_even_after_an_empty_page(self):
    service = Mock()
    items = service.playlistItems.return_value
    second = Mock()
    items.list.return_value.execute.return_value = {'nextPageToken': 'next'}
    second.execute.return_value = {'items': [{}, {'snippet': {
        'title': 'Été', 'resourceId': {'videoId': 'example'}}}]}
    items.list_next.side_effect = [second, None]
    self.assertEqual(list(my_uploads.iter_uploads(service, 'uploads')), [('Été', 'example')])
    self.assertEqual(items.list_next.call_count, 2)

  def test_search_groups_mixed_results(self):
    service = Mock()
    service.search.return_value.list.return_value.execute.return_value = {'items': [
        {'id': {'kind': 'youtube#video', 'videoId': 'v'}, 'snippet': {'title': 'A &amp; B'}},
        {'id': {'kind': 'youtube#channel', 'channelId': 'c'}},
        {'id': {'kind': 'youtube#playlist', 'playlistId': 'p'}},
        {'id': {'kind': 'youtube#video'}}, {},
    ]}
    self.assertEqual(search.youtube_search(service, 'music', 5), {
        'Videos': ['A & B (v)'], 'Channels': ['(untitled) (c)'], 'Playlists': ['(untitled) (p)'],
    })

  def test_invalid_page_size_does_not_contact_youtube(self):
    with patch.object(search, 'build') as build, patch('sys.argv', ['search.py', '--max-results', '51']):
      with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
        search.main()
      build.assert_not_called()


def offline_service(*pages):
  """Use YouTube's bundled discovery document and a wholly synthetic transport."""
  http = HttpMockSequence([({'status': '200'}, json.dumps(page)) for page in pages])
  service = build('youtube', 'v3', http=http, static_discovery=True, cache_discovery=False)
  return service, http


class ReadOnlyTransportTest(unittest.TestCase):
  def test_search_only_requests_extra_pages_when_asked(self):
    for limit in [1, 2]:
      with self.subTest(pages=limit):
        service, http = offline_service(
            {'nextPageToken': 'next'},
            {'items': [{'id': {'kind': 'youtube#channel', 'channelId': 'c'}}],
             'nextPageToken': 'unused'})
        groups = search.youtube_search(service, 'été', 3, limit)
        self.assertEqual(groups['Channels'], ['(untitled) (c)'] if limit == 2 else [])
        self.assertEqual(len(http.request_sequence), limit)
        for index, (uri, method, _, _) in enumerate(http.request_sequence):
          query = parse_qs(urlsplit(uri).query)
          self.assertEqual(method, 'GET')
          self.assertEqual(query['q'], ['été'])
          self.assertEqual(query['maxResults'], ['3'])
          self.assertEqual(query.get('pageToken'), ['next'] if index else None)

  def test_broadcasts_skip_missing_ids_and_use_the_requested_filter(self):
    service, http = offline_service(
        {'items': [{}, {'id': 'b', 'snippet': {'title': 'Session'}}], 'nextPageToken': 'next'},
        {'items': [{'id': 'c'}]})
    with contextlib.redirect_stdout(io.StringIO()) as output:
      list_broadcasts.list_broadcasts(service, 'upcoming')
    self.assertIn('Session (b)', output.getvalue())
    self.assertIn('(untitled) (c)', output.getvalue())
    self.assertEqual(len(http.request_sequence), 2)
    for uri, method, _, _ in http.request_sequence:
      self.assertEqual(method, 'GET')
      self.assertEqual(parse_qs(urlsplit(uri).query)['broadcastStatus'], ['upcoming'])

  def test_uploads_stop_on_repeated_token(self):
    duplicate = {'items': [], 'nextPageToken': 'repeated'}
    service, http = offline_service(duplicate, duplicate)
    with self.assertRaises(youtube_read_only.InvalidPageError):
      list(my_uploads.iter_uploads(service, 'u'))
    self.assertEqual(len(http.request_sequence), 2)

  def test_quickstart_handles_missing_channel_views_and_a_real_zero(self):
    for entry, expected in [
        ([], 'No channel found'),
        ([{'id': 'c'}], 'Views: unavailable'),
        ([{'id': 'c', 'statistics': {'viewCount': 0}}], 'Views: 0'),
    ]:
      with self.subTest(expected=expected), contextlib.redirect_stdout(io.StringIO()) as output:
        service, _ = offline_service({'items': entry})
        quickstart.channels_list_by_username(service, part='snippet,statistics', forUsername='demo')
        self.assertIn(expected, output.getvalue())

  def test_denial_and_transport_errors_do_not_echo_the_request(self):
    for program, failure, expected in [
        (quickstart, AccessDeniedError(description='private detail'), 'Authorization'),
        (my_uploads, TimeoutError('private detail'), 'connection'),
        (list_broadcasts, youtube_read_only.ClientFileError('private detail'), 'client JSON'),
    ]:
      with self.subTest(program=program), patch('sys.argv', ['sample.py']), \
           patch.object(program, 'get_authenticated_service', side_effect=failure), \
           contextlib.redirect_stderr(io.StringIO()) as output:
        self.assertEqual(program.main(), 1)
        self.assertIn(expected, output.getvalue())
        self.assertNotIn('private detail', output.getvalue())

  def test_http_error_does_not_log_api_key_or_diagnostics(self):
    http = HttpMockSequence([({'status': '403'}, 'private response')])
    service = build('youtube', 'v3', http=http, developerKey='synthetic',
                    static_discovery=True, cache_discovery=False)
    with patch.dict(os.environ, YOUTUBE_API_KEY='synthetic'), \
         patch.object(search, 'build', return_value=service), \
         patch('sys.argv', ['search.py']), contextlib.redirect_stderr(io.StringIO()) as output:
      self.assertEqual(search.main(), 1)
    self.assertEqual(output.getvalue().strip(), 'YouTube request failed (HTTP 403).')

  def test_invalid_page_count_before_service_setup(self):
    with patch.object(search, 'build') as setup, patch('sys.argv', ['search.py', '--max-pages', '0']):
      with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
        search.main()
      setup.assert_not_called()

  def test_invalid_page_stops_without_a_second_request(self):
    service, http = offline_service({'items': 'unexpected', 'nextPageToken': 'next'})
    with self.assertRaises(youtube_read_only.InvalidPageError):
      list(my_uploads.iter_uploads(service, 'synthetic'))
    self.assertEqual(len(http.request_sequence), 1)

  def test_bad_client_file_does_not_open_a_browser(self):
    with patch.object(youtube_read_only, 'InstalledAppFlow') as flow:
      flow.from_client_secrets_file.side_effect = ValueError('invalid')
      with self.assertRaises(youtube_read_only.ClientFileError):
        youtube_read_only.get_authenticated_service('client.json')
      flow.from_client_secrets_file.return_value.run_local_server.assert_not_called()
