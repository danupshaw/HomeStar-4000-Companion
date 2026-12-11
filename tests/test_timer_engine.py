"""Synthetic payloads only. No Home Assistant/Amazon calls."""
import importlib.util
import pathlib
import unittest
P=pathlib.Path(__file__).resolve().parents[1]/"custom_components/homestar_companion/timer_engine.py"
spec=importlib.util.spec_from_file_location("timer_engine",P)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
NOW=1797000000000
def raw(id="a", end=NOW+60000, original=60000, status="ON", version=1, label=None, updated=NOW):
    return dict(type="Timer",id=id,triggerTime=end,remainingTime=max(0,end-NOW),originalDurationInMillis=original,createdDate=NOW,lastUpdatedDate=updated,status=status,version=version,timerLabel=label)
class TestTimers(unittest.TestCase):
    def setUp(self):
        self.r=m.TimerRegistry()
    def sync(self, *rows, device="d1", now=NOW, available=True):
        self.r.reconcile(device,"sensor.example","media_player.example","Example Echo",{"sorted_all":list(rows),"total_active":99},now,available)
    def t(self,id="a"):
        return next(t for t in self.r.timers.values() if t["notification_id"]==id)
    def test_multiple_deadline_expiry_and_restart(self):
        self.sync(raw(),raw("b",NOW+120000,120000))
        self.assertEqual(len(self.r.timers),2)
        self.r.tick(NOW+60001)
        self.assertEqual(self.t()["state"],"expired_inferred")
        self.assertEqual(self.t("b")["state"],"counting_down")
        self.assertEqual(len(self.r.alerts),1)
        self.r=m.TimerRegistry(self.r.snapshot())
        self.r.tick(NOW+60002)
        self.assertEqual(self.r.alerts,[])
        self.assertTrue(self.r.event("d1",("sort",raw()),NOW+240000))
        self.assertEqual(self.t()["event_delay_ms"],180000)
        self.assertTrue(self.r.event("d1",raw(),NOW+250000))
        self.assertEqual(self.t()["event_arrival"],NOW+240000)
        self.assertEqual(self.r.alerts,[])
    def test_historical(self):
        self.sync(raw(end=NOW-60000))
        self.r.tick(NOW)
        self.assertEqual(self.t()["state"],"historical")
        self.assertEqual(self.r.alerts,[])
    def test_same_id_different_devices(self):
        self.sync(raw())
        self.sync(raw(),device="d2")
        self.assertEqual(len(self.r.timers),2)
    def test_ambiguous_and_labels(self):
        self.sync(raw(label="Tea"),raw("b",label="Eggs"))
        with self.assertRaises(ValueError):
            self.r.begin_command(self.t()["key"],"pause",NOW)
        payload=self.r.begin_command(self.t()["key"],"pause",NOW,"label_device")
        self.assertEqual(payload["media_content_id"],"Pause Tea timer on Example Echo")
        self.r.delivery(self.t()["key"],True)
        with self.assertRaises(ValueError):
            self.r.begin_command(self.t()["key"],"pause",NOW)
        self.r.tick(NOW+120001)
        self.assertEqual(self.t()["command"]["status"],"timed_out")
    def test_pause_resume_and_original_duration(self):
        self.sync(raw(original=240000))
        key=self.t()["key"]
        self.assertEqual(self.r.begin_command(key,"pause",NOW)["media_content_id"],"Pause 4 minutes timer on Example Echo")
        self.r.delivery(key,True)
        self.sync(raw(original=240000,status="PAUSED",version=2,updated=NOW+1000),now=NOW+1000)
        self.assertEqual(self.t()["command"]["status"],"confirmed")
        self.r.tick(NOW+61000)
        self.assertEqual(self.r.alerts,[])
        self.r.begin_command(key,"resume",NOW+62000)
        self.r.delivery(key,True)
        self.sync(raw(end=NOW+180000,original=240000,version=3,updated=NOW+63000),now=NOW+63000)
        self.assertEqual(self.t()["command"]["status"],"confirmed")
        self.assertEqual(self.t()["deadline"],NOW+180000)
    def test_off_and_failed_command(self):
        self.sync(raw())
        key=self.t()["key"]
        self.r.begin_command(key,"cancel",NOW)
        self.r.delivery(key,False)
        self.assertEqual(self.t()["command"]["status"],"failed")
        self.r.begin_command(key,"cancel",NOW+100)
        self.r.delivery(key,True)
        self.sync(raw(status="OFF",version=2,updated=NOW+1000),now=NOW+1000)
        self.assertEqual(self.t()["state"],"cleared")
        self.assertEqual(self.t()["command"]["status"],"ambiguous")
        self.r.tick(NOW+70000)
        self.assertEqual(self.r.alerts,[])
    def test_missing_and_unavailable(self):
        self.sync(raw())
        self.sync(available=False)
        self.assertTrue(self.t()["uncertain"])
        self.r.tick(NOW+60001)
        self.assertTrue(self.r.alerts[0]["uncertain"])
        self.r.acknowledge(self.t()["key"])
        self.assertTrue(self.t()["acknowledged"])
        self.assertEqual(self.t()["state"],"expired_inferred")
    def test_rename_and_stale_payload(self):
        self.sync(raw(version=2,updated=NOW+1000))
        key=self.t()["key"]
        self.r.reconcile("d1","sensor.renamed","media_player.renamed","Renamed Echo",{"sorted_active":[raw(version=3,updated=NOW+2000)]},NOW+2000)
        self.assertEqual(self.t()["key"],key)
        self.assertEqual(self.t()["player_id"],"media_player.renamed")
        self.sync(raw(status="OFF",version=1,updated=NOW))
        self.assertEqual(self.t()["state"],"counting_down")
    def test_mixed_units_and_payload_variants(self):
        self.assertEqual(m.phrase_duration(3661000),"1 hour and 1 minute and 1 second")
        import json
        self.assertEqual(len(m.records({"sorted_active":json.dumps([[0,raw()]])})),1)
        self.assertEqual(m.records({"sorted_active":[{"type":"Alarm"}]}),[])
if __name__=="__main__":
    unittest.main()
