#!/usr/bin/env python3
"""List the signed-in channel's YouTube broadcasts with a given status."""

import argparse
import sys

from youtube_read_only import get_authenticated_service, iter_items, report_errors

VALID_BROADCAST_STATUSES = ('all', 'active', 'completed', 'upcoming')


def list_broadcasts(youtube, broadcast_status):
  print(f'Broadcasts with status "{broadcast_status}":')
  broadcasts = youtube.liveBroadcasts()
  request = broadcasts.list(broadcastStatus=broadcast_status, part='id,snippet', maxResults=50)
  count = 0
  for broadcast in iter_items(broadcasts, request):
    if broadcast.get('id'):
      title = (broadcast.get('snippet') or {}).get('title') or '(untitled)'
      print(f"{title} ({broadcast['id']})")
      count += 1
  if not count:
    print('(none)')


@report_errors
def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--client-secrets', default='client_secret.json',
                      help='Path to your Desktop app OAuth client JSON')
  parser.add_argument('--broadcast-status', help='Broadcast status',
                      choices=VALID_BROADCAST_STATUSES, default='all')
  options = parser.parse_args()
  service = get_authenticated_service(options.client_secrets)
  list_broadcasts(service, options.broadcast_status)
  return 0


if __name__ == '__main__':
  sys.exit(main())
