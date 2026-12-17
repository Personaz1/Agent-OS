from copy import deepcopy
from unittest import TestCase
from empirical_record import validate, digest
from jsonschema.exceptions import ValidationError

def fixture():
    blank="a"*64
    registered="2024-01-01T00:00:00Z"; target="2024-02-01T00:00:00Z"
    available="2024-02-02T00:00:00Z"; cutoff="2024-01-15T00:00:00Z"; end="2024-02-03T00:00:00Z"
    def ev(id,kind,available):
        return dict(id=id,kind=kind,uri="https://example.org/"+id,sha256=blank,source_version="r1",
                    available_at=available,retrieved_at=end,licence="synthetic")
    d=dict(schema_version="1.0.0",id="case-01",domain="civilization_os",kind="forecast",
        hypothesis="candidate beats persistence in paired MAE",hypothesis_key="exp-01",
        model=dict(id="demo",version="v1",config_sha256=blank,producer_id="p",producer_dependency_group="g1"),
        registration=dict(mode="prospective",registered_at=registered,origin=cutoff,target_at=target,
          split_id="split1",split_role="prospective",metric="absolute_error",acceptance_rule="candidate error < baseline error",
          manifest_sha256=blank,registry_ref="https://example.org/reg",target_vintage_policy="first_release"),
        prediction=dict(target="demand",unit="GWh",value=10,interval=dict(lower=9,upper=11,coverage=.9)),
        baseline=dict(id="persistence",version="v1",target="demand",unit="GWh",value=8,manifest_sha256=blank),
        observations=[dict(state="observed",target="demand",unit="GWh",value=11,valid_at=target,
                           available_at=available,source_version="r1",evidence_id="obs")],
        evidence=[ev("train","input",registered),ev("reg","registration",registered),
                  ev("obs","observation",available),ev("check","verification",end)],
        verification=dict(verifier_id="v",organization_or_boundary="separate",dependency_group="g2",
          method="deterministic_oracle",protocol_sha256=blank,evidence_id="check",verified_at=end,blind_to_assignment=True),
        verdict="supported",recorded_at=end,supersedes_id=None,revocation=None)
    return d

class RecordTests(TestCase):
    def test_valid_and_digest(self):
        x=fixture(); self.assertIs(validate(x),x)
        self.assertEqual(digest(x),digest(dict(reversed(list(x.items())))))
    def test_not_supported_is_valid_negative_evidence(self):
        x=fixture(); x["verdict"]="not_supported"; x["observations"][0]["value"]=4; self.assertIs(validate(x),x)
    def test_late_revision_is_not_input(self):
        x=fixture(); x["evidence"][0]["available_at"]="2024-01-17T00:00:00Z"
        with self.assertRaisesRegex(ValueError,"post-origin"):validate(x)
    def test_self_or_same_dependency_group_rejected(self):
        for k,v in (("verifier_id","p"),("dependency_group","g1")):
            x=fixture();x["verification"][k]=v
            with self.assertRaisesRegex(ValueError,"non-independent"):validate(x)
    def test_null_not_zero(self):
        x=fixture(); x["observations"][0]["state"]="missing"
        with self.assertRaisesRegex(ValueError,"remain null"):validate(x)
    def test_required_registration_bytes(self):
        x=fixture();x["evidence"][1]["sha256"]="b"*64
        with self.assertRaisesRegex(ValueError,"registration artifact"):validate(x)
    def test_latest_vintage_and_scenario_cannot_certify(self):
        x=fixture(); x["registration"]["mode"]="latest_vintage_only"
        with self.assertRaisesRegex(ValueError,"exploratory"):validate(x)
        x=fixture();x["kind"]="scenario";x["registration"]["mode"]="scenario"
        with self.assertRaisesRegex(ValueError,"scenario"):validate(x)
    def test_revocation_is_linked(self):
        x=fixture();x.update(verdict="revoked",id="case-01-r2",supersedes_id="case-01",
             revocation=dict(previous_record_id="case-01",revoked_at=x["recorded_at"],reason="superseded evidence",by="audit"))
        self.assertIs(validate(x),x)
        x["supersedes_id"]=None
        with self.assertRaisesRegex(ValueError,"revocation linkage"):validate(x)
    def test_incomplete_or_wrong_units(self):
        x=fixture(); del x["prediction"]["target"]
        with self.assertRaises(ValidationError):validate(x)
        x=fixture();x["baseline"]["unit"]="MW"
        with self.assertRaisesRegex(ValueError,"baseline"):validate(x)
