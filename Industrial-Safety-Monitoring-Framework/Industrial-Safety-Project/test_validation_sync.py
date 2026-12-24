"""Test the desktop command protocol and new-reading watchdog refresh."""
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import presentation_demo as d

NOW = datetime(2026,12,24,1,0,tzinfo=timezone.utc)
def row(ident, age=0, t=31, gas=304, vib=0):
    return (ident,t,80,gas,vib,(NOW-timedelta(seconds=age)).isoformat())

def session():
    return dict(deadline=60,last_id=None,last_level=None,signal=d.SIGNALS[1],
                medium=29,high=30,last_windows=0)

class ProtocolTests(unittest.TestCase):
    def test_wire_format_all_contexts(self):
        for signal,code in zip(d.SIGNALS,"vthg"):
            for level,char in zip(("Low","Medium","High"),"gyr"):
                self.assertEqual(d.command_payload(level,"live_bench",signal),"V"+code+char)
                self.assertEqual(d.command_payload(level,"synthetic_demo"),"S"+char)
                self.assertEqual(d.command_payload(level),char)
            self.assertEqual(d.command_payload("Off","live_bench",signal),"o")
        with self.assertRaises(ValueError):
            d.command_payload("High","unknown")
        with self.assertRaises(KeyError):
            d.command_payload("High","live_bench","unknown")

    @patch.object(d,"publish_command",return_value=d.ACK)
    @patch.object(d,"record_demo",return_value=d.ACK)
    def test_transition_then_same_level_renews_without_extra_event(self,log,send):
        state,level,_,outcome=d.advance_validation(session(),[row(1)],NOW,0)
        self.assertEqual((level,outcome),("High",d.ACK))
        log.assert_called_once()
        self.assertIsNotNone(state)
        send.assert_not_called()
        state,_,_,outcome=d.advance_validation(state,[row(1)],NOW,2)
        self.assertIsNone(outcome)
        send.assert_not_called()
        state,_,_,outcome=d.advance_validation(state,[row(2)],NOW,3)
        send.assert_called_once_with("High","live_bench",d.SIGNALS[1])
        log.assert_called_once()
        self.assertEqual(outcome,d.ACK)
        state,level,_,_=d.advance_validation(state,[row(3,t=28)],NOW,6)
        self.assertEqual(level,"Low")
        self.assertEqual(log.call_count,2)

    @patch.object(d,"publish_command")
    @patch.object(d,"record_demo")
    def test_stale_and_expired_do_not_renew(self,log,send):
        state,_,_,why=d.advance_validation(session(),[row(1)],NOW,60)
        self.assertIsNone(state)
        self.assertIn("time limit",why)
        state,_,_,why=d.advance_validation(session(),[row(1,age=11)],NOW,3)
        self.assertIsNone(state)
        self.assertIn("stale",why)
        log.assert_not_called()
        send.assert_not_called()

    @patch.object(d,"publish_command",side_effect=RuntimeError("broker lost"))
    @patch.object(d,"record_demo",return_value=d.ACK)
    def test_failed_refresh_ends_session(self,log,send):
        state,*_=d.advance_validation(session(),[row(1)],NOW,0)
        state,_,_,why=d.advance_validation(state,[row(2)],NOW,3)
        self.assertIsNone(state)
        self.assertIn("broker lost",why)

    @patch.object(d,"record_demo",return_value="Publish not confirmed: initial failure")
    def test_failed_initial_request_ends_session(self,log):
        state,_,_,why=d.advance_validation(session(),[row(1)],NOW,0)
        self.assertIsNone(state)
        self.assertIn("initial failure",why)

if __name__=="__main__":unittest.main()
