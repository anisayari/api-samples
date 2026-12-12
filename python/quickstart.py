#!/usr/bin/env python3
"""Read a YouTube channel's public details using a Desktop app OAuth client."""

import argparse
import sys

from youtube_read_only import get_authenticated_service, iter_items, report_errors


def channels_list_by_username(service, **kwargs):
  channels = service.channels()
  results = iter_items(channels, channels.list(**kwargs), max_pages=1)
  channel = next(results, None)
  if not channel:
    print('No channel found for that username.')
    return
  name = (channel.get('snippet') or {}).get('title') or '(untitled)'
  views = (channel.get('statistics') or {}).get('viewCount')
  print(f"{name} ({channel.get('id') or 'ID unavailable'})")
  print('Views:', views if views is not None else 'unavailable')


@report_errors
def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--client-secrets', default='client_secret.json',
                      help='Path to your Desktop app OAuth client JSON')
  parser.add_argument('--username', default='GoogleDevelopers', help='Legacy YouTube username')
  options = parser.parse_args()
  username = options.username.strip()
  if not username:
    parser.error('--username cannot be empty')
  service = get_authenticated_service(options.client_secrets)
  channels_list_by_username(service, part='snippet,statistics', forUsername=username)
  return 0


if __name__ == '__main__':
  sys.exit(main())
