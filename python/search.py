#!/usr/bin/env python3
"""Search public YouTube videos, channels and playlists by keyword."""

import argparse
import html
import os
import sys

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


RESULT_TYPES = {
    'youtube#video': ('Videos', 'videoId'),
    'youtube#channel': ('Channels', 'channelId'),
    'youtube#playlist': ('Playlists', 'playlistId'),
}


def youtube_search(youtube, query, max_results):
  response = youtube.search().list(
      q=query, part='snippet', maxResults=max_results).execute()
  groups = {label: [] for label, _ in RESULT_TYPES.values()}
  for item in response.get('items', []):
    resource = item.get('id', {})
    kind = resource.get('kind')
    if kind not in RESULT_TYPES:
      continue
    label, id_field = RESULT_TYPES[kind]
    if resource.get(id_field):
      title = html.unescape(item.get('snippet', {}).get('title') or '(untitled)')
      groups[label].append(f'{title} ({resource[id_field]})')
  return groups


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--q', help='Search term', default='Google')
  parser.add_argument('--max-results', type=int, default=25, help='Results per page (1–50)')
  options = parser.parse_args()
  if not options.q.strip():
    parser.error('--q cannot be empty')
  if not 1 <= options.max_results <= 50:
    parser.error('--max-results must be between 1 and 50')
  key = os.getenv('YOUTUBE_API_KEY', '').strip()
  if not key:
    parser.error('Set YOUTUBE_API_KEY before running a search.')
  try:
    youtube = build('youtube', 'v3', developerKey=key)
    for label, entries in youtube_search(youtube, options.q.strip(), options.max_results).items():
      print(label)
      print('\n'.join(entries) or '(none)')
      print()
  except HttpError as error:
    # The request URL can include the API key. Keep it out of terminal logs.
    print(f'YouTube request failed (HTTP {error.resp.status}).', file=sys.stderr)
    return 1
  return 0


if __name__ == '__main__':
  sys.exit(main())
