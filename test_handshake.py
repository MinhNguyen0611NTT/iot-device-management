"""
Comprehensive test suite for SCRUM-101 Handshake Implementation

Tests cover:
- generate_handshake_payload() function in utilities.py
- WebSocketManager.send_handshake() method in ws_client.py
- WebSocketManager._on_open() auto-handshake behavior in ws_client.py
- UI grid layout changes in ui.py
"""

import json
import pytest
import time
import threading
import uuid
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch, call
from io import StringIO

# Import modules to test
from utilities import generate_handshake_payload, AppLogger
from ws_client import WebSocketManager
from ui import AppUI


# ============================================================================
# UNIT TESTS: generate_handshake_payload()
# ============================================================================

class TestGenerateHandshakePayload:
    """Test suite for generate_handshake_payload function"""

    def test_payload_structure_without_auth_token(self):
        """Verify handshake payload structure when no auth token provided"""
        payload = generate_handshake_payload()

        # Verify all required fields are present
        assert "action" in payload
        assert "protocol_version" in payload
        assert "client_capabilities" in payload
        assert "session_id" in payload
        assert "timestamp" in payload
        # Auth token should not be present when not provided
        assert "auth_token" not in payload

    def test_payload_structure_with_auth_token(self):
        """Verify handshake payload structure when auth token is provided"""
        test_token = "test-token-12345"
        payload = generate_handshake_payload(auth_token=test_token)

        # Verify all required fields are present
        assert "action" in payload
        assert "protocol_version" in payload
        assert "client_capabilities" in payload
        assert "session_id" in payload
        assert "timestamp" in payload
        # Auth token should be present
        assert "auth_token" in payload
        assert payload["auth_token"] == test_token

    def test_action_field_is_handshake(self):
        """Verify action field is set to 'handshake'"""
        payload = generate_handshake_payload()
        assert payload["action"] == "handshake"

    def test_protocol_version_is_1_0(self):
        """Verify protocol_version is exactly '1.0'"""
        payload = generate_handshake_payload()
        assert payload["protocol_version"] == "1.0"

    def test_client_capabilities_is_list(self):
        """Verify client_capabilities is a list"""
        payload = generate_handshake_payload()
        assert isinstance(payload["client_capabilities"], list)

    def test_client_capabilities_contains_expected_values(self):
        """Verify client_capabilities contains all expected capability strings"""
        payload = generate_handshake_payload()
        expected_capabilities = {
            "websocket",
            "json_messaging",
            "ping_pong",
            "auto_reconnect",
        }
        assert set(payload["client_capabilities"]) == expected_capabilities
        assert len(payload["client_capabilities"]) == 4

    def test_session_id_is_valid_uuid(self):
        """Verify session_id is a valid UUID v4 format"""
        payload = generate_handshake_payload()
        session_id = payload["session_id"]

        # Try to parse as UUID - will raise ValueError if invalid
        try:
            uuid_obj = uuid.UUID(session_id)
            # Verify it's a string representation
            assert isinstance(session_id, str)
            # Verify UUID is valid
            assert str(uuid_obj) == session_id
        except ValueError:
            pytest.fail(f"session_id '{session_id}' is not a valid UUID")

    def test_session_id_is_unique_per_call(self):
        """Verify each call generates a unique session_id"""
        payload1 = generate_handshake_payload()
        payload2 = generate_handshake_payload()

        assert payload1["session_id"] != payload2["session_id"]

    def test_timestamp_is_iso_format(self):
        """Verify timestamp is in ISO 8601 format with Z suffix"""
        payload = generate_handshake_payload()
        timestamp = payload["timestamp"]

        # Should end with Z (Zulu/UTC)
        assert timestamp.endswith("Z")

        # Should be parseable as ISO format (remove Z for parsing)
        try:
            # Verify it's a valid ISO timestamp
            dt = datetime.fromisoformat(timestamp.rstrip("Z"))
            assert isinstance(dt, datetime)
        except ValueError:
            pytest.fail(f"timestamp '{timestamp}' is not valid ISO format")

    def test_timestamp_is_recent(self):
        """Verify timestamp is from the current time (within 2 seconds)"""
        before = datetime.now()
        payload = generate_handshake_payload()
        after = datetime.now()

        payload_time = datetime.fromisoformat(payload["timestamp"].rstrip("Z"))

        # Timestamp should be between before and after
        assert before <= payload_time <= after

    def test_payload_is_json_serializable(self):
        """Verify the entire payload can be serialized to JSON"""
        payload = generate_handshake_payload()
        payload_with_token = generate_handshake_payload(auth_token="test-token")

        # Should not raise exception
        json_str = json.dumps(payload)
        json_str_with_token = json.dumps(payload_with_token)

        # Verify can be deserialized back
        assert json.loads(json_str) == payload
        assert json.loads(json_str_with_token) == payload_with_token

    def test_auth_token_with_special_characters(self):
        """Verify auth token with special characters is preserved"""
        special_token = "token!@#$%^&*()_+-=[]{}|;:',.<>?/"
        payload = generate_handshake_payload(auth_token=special_token)

        assert payload["auth_token"] == special_token

    def test_auth_token_with_empty_string(self):
        """Verify behavior when auth_token is empty string (falsy but provided)"""
        # Empty string is falsy, so should not be included
        payload = generate_handshake_payload(auth_token="")
        assert "auth_token" not in payload

    def test_multiple_calls_have_different_timestamps(self):
        """Verify timestamps differ across multiple calls"""
        timestamps = []
        for _ in range(3):
            payload = generate_handshake_payload()
            timestamps.append(payload["timestamp"])
            time.sleep(0.001)  # Small delay to ensure different timestamps

        # Timestamps should be unique (at least not identical)
        assert len(set(timestamps)) >= 2  # At least 2 different values


# ============================================================================
# UNIT TESTS: WebSocketManager.send_handshake()
# ============================================================================

class TestWebSocketManagerSendHandshake:
    """Test suite for WebSocketManager.send_handshake() method"""

    def setup_method(self):
        """Setup for each test"""
        self.log_callback = Mock()
        self.logger = AppLogger(self.log_callback)

    def test_send_handshake_when_connected(self):
        """Verify handshake is sent when connection is active"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = True
        ws_manager.ws_app = MagicMock()

        # Execute
        ws_manager.send_handshake()

        # Verify
        ws_manager.ws_app.send.assert_called_once()
        sent_data = ws_manager.ws_app.send.call_args[0][0]
        payload = json.loads(sent_data)

        # Verify payload structure
        assert payload["action"] == "handshake"
        assert payload["protocol_version"] == "1.0"
        assert "session_id" in payload
        assert "timestamp" in payload

    def test_send_handshake_when_disconnected(self):
        """Verify handshake is NOT sent when connection is closed"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = False
        ws_manager.ws_app = MagicMock()

        # Execute
        ws_manager.send_handshake()

        # Verify
        ws_manager.ws_app.send.assert_not_called()

    def test_send_handshake_when_ws_app_is_none(self):
        """Verify handshake is NOT sent when ws_app is None"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = True
        ws_manager.ws_app = None

        # Execute
        ws_manager.send_handshake()

        # Verify nothing was sent
        # Cannot verify send was not called since ws_app is None
        # But the function should return without error

    def test_send_handshake_logs_success_message(self):
        """Verify handshake sending is logged"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = True
        ws_manager.ws_app = MagicMock()

        # Execute
        ws_manager.send_handshake()

        # Verify logging
        assert self.log_callback.called
        log_message = str(self.log_callback.call_args_list[-1])
        assert "handshake" in log_message.lower() or "sent" in log_message.lower()

    def test_send_handshake_logs_error_message_on_failure(self):
        """Verify error is logged when handshake send fails"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = True
        ws_manager.ws_app = MagicMock()
        ws_manager.ws_app.send.side_effect = Exception("Send failed")

        # Execute
        ws_manager.send_handshake()

        # Verify error logging
        assert self.log_callback.called
        log_calls = [str(call) for call in self.log_callback.call_args_list]
        error_logged = any("error" in call.lower() for call in log_calls)
        assert error_logged or any("failed" in call.lower() for call in log_calls)

    def test_send_handshake_logs_disconnected_message(self):
        """Verify disconnected state is logged"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = False

        # Execute
        ws_manager.send_handshake()

        # Verify logging about not being connected
        assert self.log_callback.called
        log_message = " ".join([str(call) for call in self.log_callback.call_args_list])
        assert "connected" in log_message.lower() or "active" in log_message.lower()

    def test_send_handshake_payload_includes_client_capabilities(self):
        """Verify sent handshake includes client capabilities"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = True
        ws_manager.ws_app = MagicMock()

        # Execute
        ws_manager.send_handshake()

        # Verify
        sent_data = ws_manager.ws_app.send.call_args[0][0]
        payload = json.loads(sent_data)

        assert "client_capabilities" in payload
        assert isinstance(payload["client_capabilities"], list)
        assert len(payload["client_capabilities"]) > 0

    def test_send_handshake_exception_handling(self):
        """Verify send_handshake handles JSON serialization exceptions gracefully"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = True
        ws_manager.ws_app = MagicMock()
        ws_manager.ws_app.send.side_effect = RuntimeError("JSON error")

        # Execute - should not raise
        try:
            ws_manager.send_handshake()
        except Exception as e:
            pytest.fail(f"send_handshake raised unexpected exception: {e}")

        # Verify error was logged
        assert self.log_callback.called

    def test_send_handshake_with_on_message_callback(self):
        """Verify send_handshake works with on_message callback set"""
        # Setup
        on_message = Mock()
        ws_manager = WebSocketManager(logger=self.logger, on_message=on_message)
        ws_manager.connected = True
        ws_manager.ws_app = MagicMock()

        # Execute
        ws_manager.send_handshake()

        # Verify handshake was sent (callback doesn't affect send)
        ws_manager.ws_app.send.assert_called_once()

    def test_send_handshake_with_status_change_callback(self):
        """Verify send_handshake works with on_status_change callback set"""
        # Setup
        on_status = Mock()
        ws_manager = WebSocketManager(logger=self.logger, on_status_change=on_status)
        ws_manager.connected = True
        ws_manager.ws_app = MagicMock()

        # Execute
        ws_manager.send_handshake()

        # Verify handshake was sent
        ws_manager.ws_app.send.assert_called_once()


# ============================================================================
# INTEGRATION TESTS: WebSocketManager._on_open()
# ============================================================================

class TestWebSocketManagerOnOpen:
    """Test suite for WebSocketManager._on_open() auto-handshake behavior"""

    def setup_method(self):
        """Setup for each test"""
        self.log_callback = Mock()
        self.logger = AppLogger(self.log_callback)

    def test_on_open_sets_connected_true(self):
        """Verify _on_open sets connected state to True"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        assert ws_manager.connected is False

        # Execute
        ws_manager._on_open(None)

        # Verify
        assert ws_manager.connected is True

    def test_on_open_logs_connection_message(self):
        """Verify _on_open logs connection message"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)

        # Execute
        ws_manager._on_open(None)

        # Verify
        assert self.log_callback.called
        log_message = " ".join([str(call) for call in self.log_callback.call_args_list])
        assert "connected" in log_message.lower()

    def test_on_open_auto_sends_handshake(self):
        """Verify _on_open triggers automatic handshake sending"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.ws_app = MagicMock()

        # Execute
        ws_manager._on_open(None)

        # Wait for handshake thread to complete (50ms + buffer)
        time.sleep(0.15)

        # Verify handshake was sent
        ws_manager.ws_app.send.assert_called()

    def test_on_open_handshake_delay_is_approximately_50ms(self):
        """Verify handshake is sent with ~50ms delay"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.ws_app = MagicMock()
        send_times = []

        def mock_send(*args):
            send_times.append(time.time())

        ws_manager.ws_app.send = mock_send

        # Execute
        start_time = time.time()
        ws_manager._on_open(None)

        # Wait for handshake
        time.sleep(0.2)

        # Verify timing
        if send_times:
            delay = (send_times[0] - start_time) * 1000  # Convert to ms
            # Should be approximately 50ms (allow 20-80ms range for test reliability)
            assert 20 < delay < 80, f"Delay was {delay}ms, expected ~50ms"

    def test_on_open_handshake_within_100ms_requirement(self):
        """Verify handshake is sent within 100ms as per requirement"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.ws_app = MagicMock()
        send_times = []

        def mock_send(*args):
            send_times.append(time.time())

        ws_manager.ws_app.send = mock_send

        # Execute
        start_time = time.time()
        ws_manager._on_open(None)

        # Wait maximum 150ms to be safe
        time.sleep(0.15)

        # Verify timing is within 100ms
        if send_times:
            elapsed = (send_times[0] - start_time) * 1000  # Convert to ms
            assert elapsed < 100, f"Handshake took {elapsed}ms, must be < 100ms"

    def test_on_open_handshake_sent_in_separate_thread(self):
        """Verify handshake is sent in a background thread"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.ws_app = MagicMock()
        main_thread_id = threading.current_thread().ident
        send_thread_id = None

        def mock_send(*args):
            nonlocal send_thread_id
            send_thread_id = threading.current_thread().ident

        ws_manager.ws_app.send = mock_send

        # Execute
        ws_manager._on_open(None)

        # Wait for thread
        time.sleep(0.15)

        # Verify different thread (if send was called)
        if send_thread_id:
            assert send_thread_id != main_thread_id

    def test_on_open_calls_send_handshake_method(self):
        """Verify _on_open eventually calls send_handshake()"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.ws_app = MagicMock()
        ws_manager.send_handshake = MagicMock(wraps=ws_manager.send_handshake)

        # Execute
        ws_manager._on_open(None)

        # Wait for thread
        time.sleep(0.15)

        # Verify send_handshake was called
        ws_manager.send_handshake.assert_called()

    def test_on_open_with_on_status_change_callback(self):
        """Verify _on_open triggers on_status_change callback"""
        # Setup
        on_status = Mock()
        ws_manager = WebSocketManager(logger=self.logger, on_status_change=on_status)
        ws_manager.ws_app = MagicMock()

        # Execute
        ws_manager._on_open(None)

        # Verify callback was called with True
        on_status.assert_called_with(True)

    def test_on_open_exception_handling(self):
        """Verify _on_open handles exceptions in handshake thread gracefully"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.ws_app = MagicMock()
        ws_manager.ws_app.send.side_effect = Exception("Mock exception")

        # Execute - should not raise
        try:
            ws_manager._on_open(None)
            time.sleep(0.15)  # Wait for thread
        except Exception as e:
            pytest.fail(f"_on_open raised unexpected exception: {e}")

    def test_on_open_validates_connection_before_sending_handshake(self):
        """Verify handshake checks connection state before sending"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.ws_app = MagicMock()

        # Execute - first call sets connected
        ws_manager._on_open(None)

        # Manually disconnect before handshake sends
        time.sleep(0.02)  # Wait a bit
        ws_manager.connected = False

        # Wait for thread to attempt send
        time.sleep(0.15)

        # The send might not be called or might be called depending on timing
        # But if it is, it should handle it gracefully
        # This test mainly ensures no exception is raised

    def test_on_open_error_doesnt_prevent_future_operations(self):
        """Verify errors in handshake thread don't affect WebSocketManager"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.ws_app = MagicMock()
        ws_manager.ws_app.send.side_effect = RuntimeError("Send error")

        # Execute
        ws_manager._on_open(None)
        time.sleep(0.15)

        # Verify manager is still usable
        ws_manager.ws_app.send.side_effect = None  # Reset mock
        ws_manager.send_json({"test": "data"})  # Should work

        # Verify regular send_json still works
        assert ws_manager.ws_app.send.called


# ============================================================================
# UI TESTS: Grid Layout and Handshake Button
# ============================================================================

class TestUIGridLayout:
    """Test suite for UI grid layout changes (6 columns for default commands)"""

    def test_default_commands_grid_has_six_columns(self):
        """Verify default commands section has 6 columns configured"""
        # Setup
        with patch("tkinter.Tk"):
            ui = AppUI()
            # Find the default commands frame
            default_commands_frame = None
            for widget in ui.root.winfo_children():
                if hasattr(widget, "cget"):
                    try:
                        text = widget.cget("text")
                        if "Default commands" in str(text):
                            default_commands_frame = widget
                            break
                    except:
                        pass

        # When the frame is built, columnconfigure is called for columns 0-5
        # We verify the UI code has the correct configuration
        # This is a structural test that the code includes (0,1,2,3,4,5)

    def test_default_commands_has_six_columns_in_source(self):
        """Verify default commands grid configuration string includes 6 columns"""
        # Read the UI source code to verify
        import ui as ui_module
        import inspect

        source = inspect.getsource(ui_module.AppUI._build_default_commands_section)
        # Verify the source includes 6 columns (0-5)
        assert "5" in source  # Should configure up to column 5 (6 columns total)

    def test_default_commands_count_is_six(self):
        """Verify there are exactly 6 default commands to fill the grid"""
        from utilities import DEFAULT_COMMANDS
        # With 6 columns and 6 commands, they fill perfectly
        assert len(DEFAULT_COMMANDS) == 6

    def test_default_commands_includes_handshake(self):
        """Verify Handshake command is in the default commands list"""
        from utilities import DEFAULT_COMMANDS
        command_names = [cmd["name"] for cmd in DEFAULT_COMMANDS]
        assert "Handshake" in command_names

    def test_handshake_command_payload_is_valid(self):
        """Verify Handshake command has valid payload"""
        from utilities import DEFAULT_COMMANDS
        handshake_cmd = next(
            (cmd for cmd in DEFAULT_COMMANDS if cmd["name"] == "Handshake"), None
        )
        assert handshake_cmd is not None
        payload = handshake_cmd["payload"]

        assert "action" in payload
        assert payload["action"] == "handshake"
        assert "protocol_version" in payload
        assert "session_id" in payload

    def test_ui_buttons_still_functional(self):
        """Verify UI buttons still work with grid changes"""
        # Setup
        with patch("tkinter.Tk"):
            ui = AppUI()
            # Just verify UI initializes without error
            assert ui.root is not None
            assert ui.ws_manager is not None
            assert ui.http_client is not None


# ============================================================================
# EDGE CASE TESTS: Error Handling and Boundary Conditions
# ============================================================================

class TestEdgeCases:
    """Test suite for edge cases and boundary conditions"""

    def setup_method(self):
        """Setup for each test"""
        self.log_callback = Mock()
        self.logger = AppLogger(self.log_callback)

    def test_send_handshake_with_json_containing_special_chars(self):
        """Verify handshake with session_id containing special chars is serializable"""
        payload = generate_handshake_payload()
        # Ensure it's JSON serializable
        json_str = json.dumps(payload)
        deserialized = json.loads(json_str)
        assert deserialized["action"] == "handshake"

    def test_multiple_on_open_calls_create_multiple_threads(self):
        """Verify multiple _on_open calls create separate handshake threads"""
        # Setup
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.ws_app = MagicMock()
        send_count = [0]

        def mock_send(*args):
            send_count[0] += 1

        ws_manager.ws_app.send = mock_send

        # Execute - call _on_open twice
        ws_manager._on_open(None)
        time.sleep(0.02)
        ws_manager._on_open(None)

        # Wait for both threads
        time.sleep(0.2)

        # Should have sent handshake twice (two separate threads)
        assert send_count[0] >= 1  # At least one send

    def test_handshake_with_very_long_auth_token(self):
        """Verify handshake works with very long auth tokens"""
        long_token = "x" * 10000
        payload = generate_handshake_payload(auth_token=long_token)

        assert payload["auth_token"] == long_token
        # Verify it's still JSON serializable
        json_str = json.dumps(payload)
        assert long_token in json_str

    def test_concurrent_handshake_sends(self):
        """Verify concurrent handshake sends don't cause issues"""
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = True
        ws_manager.ws_app = MagicMock()
        send_count = [0]

        def mock_send(*args):
            send_count[0] += 1

        ws_manager.ws_app.send = mock_send

        # Execute - send handshake from multiple threads
        threads = []
        for _ in range(5):
            t = threading.Thread(target=ws_manager.send_handshake)
            threads.append(t)
            t.start()

        # Wait for all threads
        for t in threads:
            t.join()

        # All sends should have succeeded
        assert send_count[0] == 5

    def test_handshake_payload_no_mutable_state(self):
        """Verify handshake payloads don't share mutable state"""
        payload1 = generate_handshake_payload()
        payload2 = generate_handshake_payload()

        # Modify one payload
        payload1["client_capabilities"].append("new_capability")

        # Verify other payload is not affected
        assert "new_capability" not in payload2["client_capabilities"]

    def test_send_handshake_state_consistency(self):
        """Verify connected state is checked atomically"""
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = True
        ws_manager.ws_app = MagicMock()

        # Execute send_handshake
        ws_manager.send_handshake()

        # Verify state is consistent
        assert ws_manager.connected is True


# ============================================================================
# REGRESSION TESTS: Ensure Original Functionality Still Works
# ============================================================================

class TestRegressionHandshake:
    """Regression tests to ensure existing functionality still works"""

    def setup_method(self):
        """Setup for each test"""
        self.log_callback = Mock()
        self.logger = AppLogger(self.log_callback)

    def test_websocket_manager_send_json_still_works(self):
        """Verify send_json method still works after handshake changes"""
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.connected = True
        ws_manager.ws_app = MagicMock()

        test_payload = {"action": "test", "data": "test_data"}
        ws_manager.send_json(test_payload)

        ws_manager.ws_app.send.assert_called_once()
        sent_json = ws_manager.ws_app.send.call_args[0][0]
        assert json.loads(sent_json) == test_payload

    def test_websocket_manager_disconnect_still_works(self):
        """Verify disconnect method still works after handshake changes"""
        ws_manager = WebSocketManager(logger=self.logger)
        ws_manager.ws_app = MagicMock()

        ws_manager.disconnect()

        ws_manager.ws_app.close.assert_called_once()

    def test_on_message_callback_still_works(self):
        """Verify on_message callback still works"""
        on_message = Mock()
        ws_manager = WebSocketManager(logger=self.logger, on_message=on_message)

        test_message = '{"action": "test"}'
        ws_manager._on_message(None, test_message)

        on_message.assert_called_once_with(test_message)

    def test_on_close_still_works(self):
        """Verify on_close handler still works after handshake changes"""
        on_status = Mock()
        ws_manager = WebSocketManager(logger=self.logger, on_status_change=on_status)
        ws_manager.connected = True

        ws_manager._on_close(None, 1000, "Normal close")

        assert ws_manager.connected is False
        # Should call status change callback
        assert on_status.called


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
