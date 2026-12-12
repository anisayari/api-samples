#!/usr/bin/env python3
"""List the signed-in channel's uploads using the read-only YouTube scope."""

import argparse
import sys

from youtube_read_only import get_authenticated_service, iter_items, report_errors


def get_my_uploads_list(youtube):
  channels = youtube.channels()
  request = channels.list(mine=True, part='contentDetails')
  for channel in iter_items(channels, request, max_pages=1):
    playlists = (channel.get('contentDetails') or {}).get('relatedPlaylists') or {}
    if playlists.get('uploads'):
      return playlists['uploads']
  return None


def iter_uploads(youtube, playlist_id):
  """Yield the title and ID of each available video in playlist order."""
  items = youtube.playlistItems()
  request = items.list(playlistId=playlist_id, part='snippet', maxResults=50)
  for item in iter_items(items, request):
    snippet = item.get('snippet') or {}
    video_id = (snippet.get('resourceId') or {}).get('videoId')
    if video_id:
      yield snippet.get('title') or '(untitled)', video_id


@report_errors
def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--client-secrets', default='client_secret.json',
                      help='Path to your Desktop app OAuth client JSON')
  options = parser.parse_args()
  youtube = get_authenticated_service(options.client_secrets)
  playlist_id = get_my_uploads_list(youtube)
  if not playlist_id:
    print('No uploads playlist was found for this account.')
    return 0
  print(f'Videos in playlist {playlist_id}')
  for title, video_id in iter_uploads(youtube, playlist_id):
    print(f'{title} ({video_id})')
  return 0


if __name__ == '__main__':
  sys.exit(main())
