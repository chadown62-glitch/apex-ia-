"""Existing mission orchestration with a real local HTTP fixture, not a DB or model."""
import threading
import unittest
from dataclasses import replace
from http.server import HTTPServer
from unittest.mock import Mock, patch

from apex.config.schema import ModelEndpoint
from apex.errors import PolicyDenied
from apex.missions.execution import generate_mission_response
from apex.missions.model import Mission
from apex.missions.service import MissionService
from apex.missions.states import MissionState
from apex.models.model import GenerationResult
from apex.obs.status import Measurement
from apex.policy.engine import PolicyEngine
from apex.policy.model import Action, Subject
from tests.test_lmstudio_provider import Fixture


class MissionLocalProviderTests(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Fixture)
        self.server.calls = 0
        self.server.wrong = False
        self.server.tool = False
        self.server.omit_usage = False
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.endpoint = ModelEndpoint("local", "lmstudio", f"http://127.0.0.1:{self.server.server_port}/v1",
                                      "test/model", 2048)
        self.mission = Mission.new(title="fixture", description="fixture", specialty="research",
                                   objective="short technical note", created_by=Subject.HUMAN.value)
        self.mission.transition(MissionState.QUEUED)
        self.service = Mock(spec=MissionService)
        self.service.get.return_value = self.mission
        self.service.mark_running.side_effect = self.running
        self.service.mark_review.side_effect = self.review
        self.service.mark_failed.side_effect = self.failed

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def running(self, _id, *, requested_by):
        PolicyEngine().authorize(requested_by, Action.LAUNCH_MISSION)
        self.mission.transition(MissionState.RUNNING)
        return self.mission

    def review(self, _id, *, result):
        self.mission.transition(MissionState.REVIEW)
        self.mission.result = result
        return self.mission

    def failed(self, _id, *, error):
        self.mission.transition(MissionState.FAILED)
        self.mission.error = error
        return self.mission

    def generate(self, endpoint=None, **options):
        return generate_mission_response(self.mission.id, mission_service=self.service,
                                         endpoint=endpoint or self.endpoint, **options)

    def test_existing_path_selects_local_provider_and_stops_at_review(self):
        value = self.generate()
        self.assertEqual(value.state, MissionState.REVIEW)
        self.assertEqual(value.result, "text")
        self.assertEqual(self.server.calls, 1)
        self.assertNotIn("tools", self.server.last)

    def test_invalid_factory_configuration_closes_running_mission(self):
        endpoint = replace(self.endpoint, url="http://example.invalid:1234/v1")
        value = self.generate(endpoint)
        self.assertEqual(value.state, MissionState.FAILED)
        self.assertEqual(value.error, "invalid model provider configuration")
        self.assertIsNone(value.result)
        self.assertEqual(self.server.calls, 0)

    def test_mismatched_response_fails(self):
        self.server.wrong = True
        value = self.generate()
        self.assertEqual(value.state, MissionState.FAILED)
        self.assertIsNone(value.result)

    def test_policy_denial_precedes_provider_selection(self):
        with patch("apex.missions.execution.get_default_model_provider") as factory:
            with self.assertRaises(PolicyDenied):
                self.generate(requested_by=Subject.RESEARCH)
            factory.assert_not_called()
        self.assertEqual(self.mission.state, MissionState.QUEUED)
        self.assertEqual(self.server.calls, 0)

    def test_provider_result_wrong_identity_not_persisted(self):
        provider = Mock()
        provider.generate.return_value = GenerationResult(
            "untrusted fixture content", "other-model", Measurement.unknown(),
            Measurement.unknown(), "stop", 0.1,
        )
        value = self.generate(model_provider=provider)
        self.assertEqual(value.state, MissionState.FAILED)
        self.assertIsNone(value.result)
        self.assertNotIn("untrusted fixture content", value.error)
