"""Desktop authorization and pagination shared by the read-only CLI samples."""

import functools
import sys

from google.auth.exceptions import GoogleAuthError
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import Error, HttpError
from httplib2 import HttpLib2Error
from oauthlib.oauth2 import OAuth2Error

SCOPES = ['https://www.googleapis.com/auth/youtube.readonly']


def get_authenticated_service(client_secrets='client_secret.json'):
  """Use a Desktop app OAuth client without persisting user credentials."""
  try:
    flow = InstalledAppFlow.from_client_secrets_file(client_secrets, SCOPES)
  except (KeyError, TypeError, ValueError, OSError) as exc:
    raise ClientFileError from exc
  credentials = flow.run_local_server(host='127.0.0.1', port=0)
  return build('youtube', 'v3', credentials=credentials)


class ClientFileError(Exception):
  """A Desktop app configuration could not be loaded."""


class InvalidPageError(Exception):
  """The API returned an unusable page or a repeated page token."""


def iter_items(resource, request, max_pages=None):
  """Follow list_next, including empty pages with a continuation token."""
  seen = set()
  pages = 0
  while request is not None and (max_pages is None or pages < max_pages):
    response = request.execute()
    if not isinstance(response, dict) or not isinstance(response.get('items', []), list):
      raise InvalidPageError
    token = response.get('nextPageToken')
    if token:
      if not isinstance(token, str) or token in seen:
        raise InvalidPageError
      seen.add(token)
    for item in response.get('items', []):
      if isinstance(item, dict):
        yield item
    pages += 1
    if max_pages is not None and pages >= max_pages:
      break
    request = resource.list_next(request, response)


def report_errors(main):
  """Keep provider responses, URLs, credentials and callback data out of errors."""
  @functools.wraps(main)
  def cli():
    try:
      return main()
    except ClientFileError:
      message = 'Check the Desktop app OAuth client JSON path and format.'
    except HttpError as error:
      message = f'YouTube request failed (HTTP {error.resp.status}).'
    except (OAuth2Error, GoogleAuthError):
      message = 'Authorization did not complete. Please try again.'
    except InvalidPageError:
      message = 'Invalid YouTube response or repeated page token. Stopping.'
    except (OSError, HttpLib2Error, Error, ValueError):
      message = 'Request failed. Check your connection and try again.'
    print(message, file=sys.stderr)
    return 1
  return cli
