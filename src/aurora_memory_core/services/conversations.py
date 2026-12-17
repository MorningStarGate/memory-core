from datetime import UTC, datetime
from uuid import uuid4

from ..domain.entities import utc_text
from ..domain.errors import CoreError, ErrorCode as E
from ..domain.records import Conversation, Message, ROLES, text
from .workspace import Workspace


def create_conversation(handle: Workspace, title: str | None = None) -> str:
    text(title, optional=True)
    with handle._transaction(write=True) as records:
        item = Conversation(str(uuid4()), handle.info().workspace_id, title, utc_text(datetime.now(UTC)))
        records.add_conversation(item)
        return item.conversation_id


def list_conversations(handle: Workspace) -> tuple[Conversation, ...]:
    with handle._transaction() as records:
        return records.conversations()


def append_message(handle: Workspace, conversation_id: str, role: str, content: str) -> Message:
    if role not in ROLES:
        raise CoreError(E.INTEGRITY_FAILURE)
    text(content)
    with handle._transaction(write=True) as records:
        if not records.has_conversation(conversation_id):
            raise CoreError(E.CONVERSATION_NOT_FOUND)
        item = Message(handle.info().workspace_id, str(uuid4()), conversation_id,
                       records.next_position(conversation_id), role, content, utc_text(datetime.now(UTC)))
        records.add_message(item)
        return item


def get_message(handle: Workspace, message_id: str) -> Message:
    with handle._transaction() as records:
        item = records.message(message_id)
        if item is None:
            raise CoreError(E.MESSAGE_NOT_FOUND)
        return item


def list_messages(handle: Workspace, conversation_id: str) -> tuple[Message, ...]:
    with handle._transaction() as records:
        if not records.has_conversation(conversation_id):
            raise CoreError(E.CONVERSATION_NOT_FOUND)
        return records.messages(conversation_id)
