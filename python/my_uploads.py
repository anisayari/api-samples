#!/usr/bin/env python3
"""List the signed-in channel's uploads using the read-only YouTube scope."""

import argparse
import sys

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


SCOPES = ['https://www.googleapis.com/auth/youtube.readonly']


def get_authenticated_service(client_secrets):
  # Use a Desktop app OAuth client. The callback listens on loopback only.
  flow = InstalledAppFlow.from_client_secrets_file(client_secrets, SCOPES)
  credentials = flow.run_local_server(host='127.0.0.1', port=0)
  return build('youtube', 'v3', credentials=credentials)


def get_my_uploads_list(youtube):
  response = youtube.channels().list(mine=True, part='contentDetails').execute()
  for channel in response.get('items', []):
    playlists = channel.get('contentDetails', {}).get('relatedPlaylists', {})
    if playlists.get('uploads'):
      return playlists['uploads']
  return None


def iter_uploads(youtube, playlist_id):
  """Yield the title and ID of each available video in playlist order."""
  items = youtube.playlistItems()
  request = items.list(playlistId=playlist_id, part='snippet', maxResults=50)
  while request is not None:
    response = request.execute()
    for item in response.get('items', []):
      snippet = item.get('snippet', {})
      video_id = snippet.get('resourceId', {}).get('videoId')
      if video_id:
        yield snippet.get('title') or '(untitled)', video_id
    request = items.list_next(request, response)


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--client-secrets', default='client_secret.json',
                      help='Path to your Desktop app OAuth client JSON')
  options = parser.parse_args()
  try:
    youtube = get_authenticated_service(options.client_secrets)
    playlist_id = get_my_uploads_list(youtube)
    if not playlist_id:
      print('No uploads playlist was found for this account.')
      return 0
    print(f'Videos in playlist {playlist_id}')
    for title, video_id in iter_uploads(youtube, playlist_id):
      print(f'{title} ({video_id})')
  except HttpError as error:
    print(f'YouTube request failed (HTTP {error.resp.status}).', file=sys.stderr)
    return 1
  except (OSError, ValueError):
    print('Check your Desktop app OAuth client file and local callback.', file=sys.stderr)
    return 1
  return 0


if __name__ == '__main__':
  sys.exit(main())
