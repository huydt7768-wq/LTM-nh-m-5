from __future__ import annotations

import json
import re
from typing import Any

from models import ClientEnvelope, ValidationResult

_ALLOWED_TYPES = frozenset({
    "PING",
    "LOGIN",
    "LOGOUT",
    "LIST_PLAYERS",
    "SEND_CHALLENGE",
    "RESPOND_CHALLENGE",
    "CANCEL_CHALLENGE",
    "RECONNECT",
})

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,20}$")
_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{3,64}$")
_TOKEN_RE = re.compile(r"^[a-zA-Z0-9_-]{20,128}$")
_REQUEST_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def _reject_non_standard_json(token: str) -> Any:
    raise ValueError(f"Giá trị JSON không hợp lệ: {token}")


class Validator:
    def __init__(self, max_message_bytes: int) -> None:
        self._max_message_bytes = max_message_bytes

    def parse_and_validate_envelope(
        self,
        raw_json: str,
    ) -> tuple[ValidationResult, ClientEnvelope | None, str | None]:
        if not raw_json or not raw_json.strip():
            return ValidationResult.fail("EMPTY_MESSAGE", "Dữ liệu gửi lên đang rỗng."), None, None

        if len(raw_json.encode("utf-8")) > self._max_message_bytes:
            return (
                ValidationResult.fail(
                    "MESSAGE_TOO_LARGE",
                    f"Thông điệp vượt quá giới hạn {self._max_message_bytes} bytes.",
                ),
                None,
                None,
            )

        try:
            root = json.loads(raw_json, parse_constant=_reject_non_standard_json)
        except (json.JSONDecodeError, ValueError):
            return ValidationResult.fail("INVALID_JSON", "Định dạng JSON không hợp lệ."), None, None

        if not isinstance(root, dict):
            return ValidationResult.fail("INVALID_FORMAT", "Thông điệp phải là một JSON object."), None, None

        extracted_request_id: str | None = None
        if "requestId" in root:
            req_id = root["requestId"]
            if not isinstance(req_id, str) or not _REQUEST_ID_RE.fullmatch(req_id):
                return (
                    ValidationResult.fail(
                        "INVALID_REQUEST_ID",
                        "requestId phải là chuỗi 1-64 ký tự chữ, số, _, -.",
                    ),
                    None,
                    None,
                )
            extracted_request_id = req_id

        raw_type = root.get("type")
        if not isinstance(raw_type, str):
            return (
                ValidationResult.fail("MISSING_TYPE", "Thiếu trường 'type' hoặc kiểu dữ liệu không hợp lệ."),
                None,
                extracted_request_id,
            )

        msg_type = raw_type.strip().upper()
        if msg_type not in _ALLOWED_TYPES:
            return (
                ValidationResult.fail("UNKNOWN_TYPE", f"Loại yêu cầu '{msg_type}' không được hỗ trợ."),
                None,
                extracted_request_id,
            )

        payload_raw = root.get("payload", {})
        if payload_raw is None:
            payload: dict[str, Any] = {}
        elif isinstance(payload_raw, dict):
            payload = payload_raw
        else:
            return (
                ValidationResult.fail("INVALID_PAYLOAD", "Trường 'payload' phải là một JSON object."),
                None,
                extracted_request_id,
            )

        envelope = ClientEnvelope(msg_type=msg_type, request_id=extracted_request_id, payload=payload)
        return ValidationResult.ok(), envelope, extracted_request_id

    def validate_login(self, payload: dict[str, Any]) -> tuple[ValidationResult, str]:
        res, username = self._get_required_str(payload, "username")
        if not res.is_valid:
            return res, ""
        if not _USERNAME_RE.fullmatch(username):
            return (
                ValidationResult.fail(
                    "INVALID_USERNAME",
                    "username phải dài 3-20 ký tự và chỉ chứa chữ, số hoặc dấu gạch dưới.",
                ),
                "",
            )
        return ValidationResult.ok(), username

    def validate_send_challenge(self, payload: dict[str, Any]) -> tuple[ValidationResult, str]:
        res, target_id = self._get_required_str(payload, "targetPlayerId")
        if not res.is_valid:
            return res, ""
        if not _ID_RE.fullmatch(target_id):
            return ValidationResult.fail("INVALID_TARGET_ID", "targetPlayerId không đúng định dạng."), ""
        return ValidationResult.ok(), target_id

    def validate_respond_challenge(self, payload: dict[str, Any]) -> tuple[ValidationResult, str, bool]:
        res, challenge_id = self._get_required_str(payload, "challengeId")
        if not res.is_valid:
            return res, "", False
        if not _ID_RE.fullmatch(challenge_id):
            return ValidationResult.fail("INVALID_CHALLENGE_ID", "challengeId không đúng định dạng."), "", False

        accept_val = payload.get("accept")
        if not isinstance(accept_val, bool):
            return (
                ValidationResult.fail(
                    "INVALID_ACCEPT",
                    "Trường 'accept' bắt buộc phải là kiểu boolean (true/false).",
                ),
                "",
                False,
            )
        return ValidationResult.ok(), challenge_id, accept_val

    def validate_cancel_challenge(self, payload: dict[str, Any]) -> tuple[ValidationResult, str]:
        res, challenge_id = self._get_required_str(payload, "challengeId")
        if not res.is_valid:
            return res, ""
        if not _ID_RE.fullmatch(challenge_id):
            return ValidationResult.fail("INVALID_CHALLENGE_ID", "challengeId không đúng định dạng."), ""
        return ValidationResult.ok(), challenge_id

    def validate_reconnect(self, payload: dict[str, Any]) -> tuple[ValidationResult, str, str]:
        res_id, player_id = self._get_required_str(payload, "playerId")
        if not res_id.is_valid:
            return res_id, "", ""
        if not _ID_RE.fullmatch(player_id):
            return ValidationResult.fail("INVALID_PLAYER_ID", "playerId không đúng định dạng."), "", ""

        res_tok, token = self._get_required_str(payload, "sessionToken")
        if not res_tok.is_valid:
            return res_tok, "", ""
        if not _TOKEN_RE.fullmatch(token):
            return ValidationResult.fail("INVALID_TOKEN_FORMAT", "sessionToken không đúng định dạng."), "", ""

        return ValidationResult.ok(), player_id, token

    @staticmethod
    def _get_required_str(payload: dict[str, Any], field_name: str) -> tuple[ValidationResult, str]:
        if not isinstance(payload, dict):
            return ValidationResult.fail("MISSING_PAYLOAD", "Thiếu đối tượng 'payload' cho yêu cầu này."), ""
        raw = payload.get(field_name)
        if not isinstance(raw, str):
            return (
                ValidationResult.fail(
                    "MISSING_OR_INVALID_FIELD",
                    f"Thiếu trường '{field_name}' hoặc không phải kiểu chuỗi.",
                ),
                "",
            )
        val = raw.strip()
        if not val:
            return ValidationResult.fail("EMPTY_FIELD", f"Trường '{field_name}' không được để trống."), ""
        return ValidationResult.ok(), val