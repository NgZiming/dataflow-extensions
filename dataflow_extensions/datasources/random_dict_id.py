import uuid

from typing import Generator


def generator() -> Generator[dict, None, None]:
    def new_dict():
        while True:
            yield {"task_id": uuid.uuid4().hex}

    return new_dict()
