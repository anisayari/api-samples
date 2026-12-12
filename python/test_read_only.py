import contextlib
import io
import unittest
from unittest.mock import Mock, patch

import my_uploads
import search


class ReadOnlySamplesTest(unittest.TestCase):
  def test_desktop_callback_uses_loopback_and_read_only_scope(self):
    with patch.object(my_uploads, 'InstalledAppFlow') as flow, patch.object(my_uploads, 'build'):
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
