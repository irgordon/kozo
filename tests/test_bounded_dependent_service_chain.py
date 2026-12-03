import json
import operator
import struct
import unittest
from functools import reduce
from pathlib import Path

from harness.governance_index_report import expected_report_text
from harness.validators_impl.schema import validate_named_document


ROOT = Path(__file__).resolve().parents[1]
WIRE = "fixed_user_request_boundary_contract.v2"
CONTEXT = "fixed_user_execution_context_contract.v1"
SESSIONS = "bounded_repeated_user_session_contract.v1"


def contract(name):
    return json.loads((ROOT / "contracts" / f"{name}.json").read_text())


class BoundedDependentServiceChainTests(unittest.TestCase):
    def test_active_successors_validate_and_link_to_their_predecessors(self):
        report = expected_report_text()
        active = report.split("## Active contracts")[1].split("\n## ")[0]
        for name in (WIRE, CONTEXT, SESSIONS):
            with self.subTest(name=name):
                doc = contract(name)
                validate_named_document(name.replace(".", "_"), doc)
                self.assertEqual(doc["status"], "active")
                self.assertTrue((ROOT / doc["adr"]).is_file())
                self.assertTrue((ROOT / doc["historical_contract"]).is_file())
                self.assertIn(f"contracts/{name}.json", active)
        self.assertEqual(contract(SESSIONS)["existing_context_contract"], f"contracts/{CONTEXT}.json")
        self.assertEqual(contract(CONTEXT)["wire_contract"], f"contracts/{WIRE}.json")

    def test_wire_partitions_and_reserved_tails(self):
        wire = contract(WIRE)
        cursor = 0
        partitions = wire["user_data_page"]["partitions"]
        for part in partitions:
            self.assertEqual(part["offset"], cursor, part["name"])
            cursor += part["size"]
        self.assertEqual(cursor, 4096)
        offsets = {p["name"]: p["offset"] for p in partitions}
        self.assertEqual(offsets["fixture_selector"], 0x138)
        for name, start, size in (("step2_query", 0x180, 40), ("step2_response", 0x1c0, 48),
                                  ("final_consumption", 0x200, 48)):
            slot = wire[name]
            self.assertEqual(offsets[name], start)
            cursor = 0
            for field in slot["fields"]:
                self.assertEqual(field["offset"], cursor)
                self.assertEqual(cursor % field["size"], 0)
                cursor += field["size"]
            self.assertEqual((cursor, slot["size_bytes"], slot["zero_tail_bytes"]), (size, size, 64 - size))

    def test_step1_consumer_preserves_record_not_operand_echoes(self):
        wire = contract(WIRE)
        self.assertEqual(wire["response"], contract("fixed_user_request_boundary_contract.v1")["response"])
        record = wire["consumption"]
        old = contract("bounded_user_response_consumption_contract.v0")["consumption_record"]
        self.assertEqual(record["fields"], old["fields"])
        self.assertEqual((record["record_version"], record["record_id"], record["validation_status"]), (1, 1, 0))
        self.assertEqual(record["response_digest_qwords"] * 8, wire["response"]["size_bytes"])
        self.assertIn({"name": "response_digest", "offset": 32, "size": 8}, record["fields"])

    def test_context_cleared_bytes_are_identical(self):
        current, proposed = contract("fixed_user_execution_context_contract.v0"), contract(CONTEXT)
        self.assertEqual(current["clear_state"], proposed["clear_state"])
        for doc in (current, proposed):
            geometry = doc["context"]
            self.assertEqual((geometry["format_version"], geometry["size_bytes"], geometry["alignment_bytes"]),
                             (1, 128, 16))
            image = bytearray([255] * 128)
            for field in geometry["fields"]:
                struct.pack_into({4: "<I", 8: "<Q"}[field["size"]], image, field["offset"], field["cleared"])
            self.assertEqual(struct.unpack("<32I", image), (1, 128, 0, 0, 4) + (0,) * 27)
        offsets = {f["name"]: f["offset"] for f in proposed["context"]["fields"]}
        self.assertEqual([offsets[k] for k in ("authorized_transition_budget", "observed_transition_count",
                                              "transaction_phase", "request_identifier")], [108, 112, 116, 120])

    def test_phase_and_budget_agree_across_contracts(self):
        ctx, sessions = contract(CONTEXT), contract(SESSIONS)
        budget = ctx["transition_budget"]
        entries = budget["entries"]
        self.assertEqual([(e["prior_count"], e["phase"], e["next_phase"]) for e in entries],
                         [(0, 0, 3), (1, 3, 4), (2, 4, 2)])
        self.assertEqual(len({e["saved_rip"] for e in entries}), 3)
        self.assertIsNone(entries[-1]["resume"])
        self.assertEqual(budget["required_lifecycle"], "ACTIVE")
        self.assertEqual(ctx["revocation"]["fault_recovery_prerequisites"]["phase"], 0)
        count = len(entries)
        self.assertEqual(count, budget["terminal_count"])
        self.assertEqual(count, sessions["session"]["transition_budget"])
        self.assertEqual(sum(e["resume"] is not None for e in entries), sessions["session"]["resumes_per_session"])
        total = count * sessions["authority"]["required_session_count"]
        self.assertEqual(total, 6)
        self.assertEqual(total, sessions["coordinator"]["terminal_state"]["observed_total_transition_count"])
        self.assertEqual(total, sessions["runtime_continuation"]["later_capabilities_after_total_transitions"])

    def test_session_vectors_and_response_checksums(self):
        wire = contract(WIRE)
        selectors = []
        for case in contract(SESSIONS)["cases"]:
            result = case["operand"] + 1
            selector = result & 1
            selectors.append(selector)
            value = wire["service"]["selector_values"][str(selector)]
            self.assertEqual((result, selector, value), (case["step1_result"], case["selector"], case["config_value"]))
            # Only the last word varies between the two example Step-1 responses.
            parent = reduce(operator.xor, [0] * 11 + [result])
            response = struct.pack("<IIIIQQQQ", 3, 3, 0, selector, value, parent, 0, 0)
            self.assertEqual(len(response), wire["step2_response"]["size_bytes"])
            digest = reduce(operator.xor, struct.unpack("<6Q", response))
            self.assertEqual(digest, (3 | 3 << 32) ^ (selector << 32) ^ value ^ parent)
            self.assertEqual(parent ^ selector ^ value, {1: 4104, 2: 10}[case["ordinal"]])
        self.assertEqual(selectors, [0, 1])

    def test_schema_rejects_budget_status_and_wire_drift(self):
        for name, path, invalid in (
            (WIRE, ("consumption", "response_digest_qwords"), 11),
            (WIRE, ("production_user_page", "sha256"), "0" * 64),
            (WIRE, ("production_user_page", "reference_commit"), "HEAD"),
            (WIRE, ("step2_response", "fields", 2, "value"), 1),
            (WIRE, ("final_consumption", "fields", 3, "value"), True),
            (WIRE, ("step2_query", "zero_tail_bytes"), 16),
            (CONTEXT, ("transition_budget", "encodings", "REQUEST_PENDING"), 1),
            (CONTEXT, ("context", "format_version"), 2),
            (SESSIONS, ("session", "transition_budget"), 4),
            (SESSIONS, ("status",), "implemented_on_main"),
        ):
            with self.subTest(name=name, path=path):
                doc = contract(name)
                node = doc
                for key in path[:-1]:
                    node = node[key]
                node[path[-1]] = invalid
                with self.assertRaises(ValueError):
                    validate_named_document(name.replace(".", "_"), doc)
