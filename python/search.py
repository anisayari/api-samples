#!/usr/bin/env python3
"""Search public YouTube videos, channels and playlists by keyword."""

import argparse
import html
import os
import sys

from googleapiclient.discovery import build

from youtube_read_only import iter_items, report_errors

RESULT_TYPES = {
    'youtube#video': ('Videos', 'videoId'),
    'youtube#channel': ('Channels', 'channelId'),
    'youtube#playlist': ('Playlists', 'playlistId'),
}


def youtube_search(youtube, query, max_results, max_pages=1):
  resource = youtube.search()
  request = resource.list(q=query, part='snippet', maxResults=max_results)
  groups = {label: [] for label, _ in RESULT_TYPES.values()}
  for item in iter_items(resource, request, max_pages=max_pages):
    resource_id = item.get('id') or {}
    kind = resource_id.get('kind')
    if kind not in RESULT_TYPES:
      continue
    label, id_field = RESULT_TYPES[kind]
    if resource_id.get(id_field):
      title = html.unescape((item.get('snippet') or {}).get('title') or '(untitled)')
      groups[label].append(f'{title} ({resource_id[id_field]})')
  return groups


@report_errors
def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--q', help='Search term', default='Google')
  parser.add_argument('--max-results', type=int, default=25, help='Results per page (1–50)')
  parser.add_argument('--max-pages', type=int, default=1,
                      help='Maximum search requests (default 1, each page consumes quota)')
  options = parser.parse_args()
  if not options.q.strip():
    parser.error('--q cannot be empty')
  if not 1 <= options.max_results <= 50:
    parser.error('--max-results must be between 1 and 50')
  if options.max_pages < 1:
    parser.error('--max-pages must be positive')
  key = os.getenv('YOUTUBE_API_KEY', '').strip()
  if not key:
    parser.error('Set YOUTUBE_API_KEY before running a search.')
  youtube = build('youtube', 'v3', developerKey=key)
  groups = youtube_search(youtube, options.q.strip(), options.max_results, options.max_pages)
  for label, entries in groups.items():
    print(label)
    print('\n'.join(entries) or '(none)')
    print()
  return 0


if __name__ == '__main__':
  sys.exit(main())
