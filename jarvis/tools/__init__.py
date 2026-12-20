from jarvis.tools.apps import open_app, open_folder, open_website
from jarvis.tools.clock import get_datetime
from jarvis.tools.memory import forget, recall, remember
from jarvis.tools.reports import list_reports, save_report
from jarvis.tools.system import get_system_report
from jarvis.tools.weather import get_weather

ALL_TOOLS = [
    get_datetime,
    get_system_report,
    get_weather,
    open_app,
    open_website,
    open_folder,
    save_report,
    list_reports,
    remember,
    forget,
    recall,
]
