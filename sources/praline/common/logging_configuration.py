from typing import Any, Dict

import logging.config


def configure_logging(configuration: Dict[str, Any]) -> None:
    """Configures logging from the 'logging' section of a praline configuration. Only entry points (scripts and the
    server) should call this; every other module just gets its logger with logging.getLogger(__name__). Loggers created
    before this call are kept enabled, so it doesn't have to run before the praline modules are imported."""
    logging_configuration = {'disable_existing_loggers': False, **configuration['logging']}
    logging.config.dictConfig(logging_configuration)
