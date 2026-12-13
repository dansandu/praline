from praline.common.file_system import FileSystem
from praline.common.pralinefile.validation.validator import validate

from typing import Any, Dict
import yaml


def parse_pralinefile(text: str) -> Dict[str, Any]:
    pralinefile = yaml.load(text, Loader=yaml.SafeLoader)
    validate(pralinefile)
    return pralinefile


def read_pralinefile(file_system: FileSystem, path: str) -> Dict[str, Any]:
    with file_system.open_file(path, 'r') as reader:
        return parse_pralinefile(reader.read())
