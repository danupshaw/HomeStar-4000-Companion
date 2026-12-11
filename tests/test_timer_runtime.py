"""Synthetic registry/runtime grouping tests, using minimal HA API stubs."""
import importlib
import importlib.util
import pathlib
import sys
import types
import unittest
from types import SimpleNamespace as N

root=pathlib.Path(__file__).resolve().parents[1]/"custom_components/homestar_companion"
def stub(name,**attrs):
    module=types.ModuleType(name)
    module.__dict__.update(attrs)
    sys.modules[name]=module
    return module
stub("homeassistant")
stub("homeassistant.const",EVENT_STATE_CHANGED="state_changed",STATE_UNAVAILABLE="unavailable",STATE_UNKNOWN="unknown")
stub("homeassistant.core",callback=lambda f:f)
stub("homeassistant.helpers")
stub("homeassistant.helpers.device_registry")
stub("homeassistant.helpers.entity_registry")
stub("homeassistant.helpers.event",async_call_later=None,async_track_point_in_utc_time=None)
stub("homeassistant.helpers.storage",Store=None)
stub("runtime_test_pkg",__path__=[str(root)])
runtime=importlib.import_module("runtime_test_pkg.timer_runtime")

def entry(entity_id, device="d", platform="alexa_media", disabled=None):
    return N(entity_id=entity_id,device_id=device,domain=entity_id.split(".")[0],platform=platform,disabled_by=disabled)
def state(attrs=None,status="idle"):
    return N(state=status,attributes=attrs or {})
def record(id):
    return dict(id=id,type="Timer",status="ON",triggerTime=1797000000000,originalDurationInMillis=60000)
class TestGrouping(unittest.TestCase):
    def test_group_by_registry_and_provider_name(self):
        entries=[entry("sensor.renamed"),entry("media_player.renamed"),entry("media_player.other",device="other")]
        states={"sensor.renamed":state({"sorted_active":[record("a")]}),"media_player.renamed":state({"supported_features":512}),"media_player.other":state({"supported_features":512})}
        result=runtime.collect_device("d",entries,states,{"d":N(name="Amazon name",name_by_user="HA alias")})
        self.assertEqual(result["player_id"],"media_player.renamed")
        self.assertEqual(result["alexa_name"],"Amazon name")
        self.assertEqual(len(result["attributes"]["sorted_all"]),1)
    def test_ambiguity_and_unavailable(self):
        entries=[entry("sensor.source"),entry("media_player.a"),entry("media_player.b"),entry("media_player.disabled",disabled="user")]
        states={"sensor.source":state({"sorted_active":[record("a")]}),**{f"media_player.{k}":state({"supported_features":512}) for k in ("a","b","disabled")}}
        devices={"d":N(name="Echo")}
        self.assertIsNone(runtime.collect_device("d",entries,states,devices)["player_id"])
        states["media_player.b"].state="unavailable"
        self.assertEqual(runtime.collect_device("d",entries,states,devices)["player_id"],"media_player.a")
        states["sensor.source"].state="unavailable"
        self.assertIsNone(runtime.collect_device("d",entries,states,devices))
    def test_ignore_non_timer_and_other_integration(self):
        entries=[entry("sensor.alarm"),entry("sensor.timer",platform="other")]
        states={"sensor.alarm":state({"sorted_active":[dict(record("a"),type="Alarm")]}),"sensor.timer":state({"sorted_active":[record("a")]})}
        self.assertIsNone(runtime.collect_device("d",entries,states,{"d":N(name="Echo")}))
if __name__=="__main__":
    unittest.main()
