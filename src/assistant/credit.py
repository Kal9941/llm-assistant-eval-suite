"""Has the API credit ended, or a spend limit been reached? Trying again does not help then.

The API has no single sign for it, and none that tells how much is left.
"""

from anthropic import APIError, APIStatusError

NO_CREDIT = "no_credit"
# These two have no error code: the documented text is the only way to know them.
_MESSAGES = ("credit balance is too low", "you have reached your specified")


def out_of_credit(error: APIError) -> bool:
    if not isinstance(error, APIStatusError):
        return False
    if error.status_code == 402 or error.error_code == "enforced_spend_limit_reached":
        return True
    message = (error.api_message or "").lower()
    return error.status_code == 400 and any(text in message for text in _MESSAGES)
