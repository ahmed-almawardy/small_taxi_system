import celery
from core.services import  delete_old_data, auto_trip_pending_reject
from celery.utils.log import get_task_logger


@celery.shared_task
def delete_unneeded_data():
    logger = get_task_logger('delete_unneeded_data')
    try:
        deleted = delete_old_data()
        logger.info(f'{deleted} OLD DATA DELETED SUCCESSFULLY')
    except Exception as e:
        logger.error(f'{e=}')


@celery.shared_task
def auto_reject_pending():
    logger = get_task_logger('auto_reject_after')
    try:
        rejected = auto_trip_pending_reject()
        logger.info(f'{rejected} TRIPS REJECTED SUCCESSFULLY')
    except Exception as e:
        logger.error(f'{e=}')


