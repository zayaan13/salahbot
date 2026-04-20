import azure.functions as func
import logging
from datetime import datetime
from ..salahbot import salahBot, param_days, param_env, param_recip  # Import from parent directory

logging.basicConfig(level=logging.INFO)

def main(mytimer: func.TimerRequest) -> None:
    if mytimer.past_due:
        logging.info('The timer is past due!')
    logging.info('Python timer trigger function started at %s', datetime.now())
    salahBot(param_days, param_env, param_recip)  # Call your existing logic
    logging.info('Python timer trigger function completed successfully at %s', datetime.now())
