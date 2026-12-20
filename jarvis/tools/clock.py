from datetime import datetime

from anthropic import beta_tool


@beta_tool
def get_datetime() -> str:
    """Get the current local date, time and day of the week on this computer."""
    now = datetime.now().astimezone()
    return now.strftime("%A, %B %d, %Y, %I:%M %p (%Z, UTC%z)")
