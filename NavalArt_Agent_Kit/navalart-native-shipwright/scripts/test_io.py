"""Isolated behavior tests. Never reads or writes real ShipSaves."""
from pathlib import Path
import copy
import hashlib
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

from audit_na import AuditError, compare_na, inspect_na
from publish_na import publish


def fixture(path, extra=False):
    root = ET.Element("root"); ship = ET.SubElement(root, "ship", author="fixture")
    part = ET.SubElement(ship, "part", id="0", instanceId="2")
    ET.SubElement(part, "data", length="1", height="1", frontWidth="1", backWidth="1")
    for name, value in [("position", "0"), ("rotation", "0"), ("scale", "1")]:
        ET.SubElement(part, name, x=value, y=value, z=value)
    unknown = ET.SubElement(ship, "part", id="35795", modname="fixture.namod", instanceId="50000", ignorePhysics="true")
    ET.SubElement(unknown, "customPart", paintChanged="False", sx="0.123456789")
    ET.SubElement(unknown, "turret", manualControl="True", evevator="7").text = "retained metadata"
    if extra:
        new = copy.deepcopy(part); new.set("instanceId", "70000"); ship.append(new)
    groups = ET.SubElement(ship, "partGroups")
    ET.SubElement(groups, "group", name="one", hotkey="1", primary="2", ids="2,50000")
    ET.SubElement(groups, "group", name="shared", hotkey="2", primary="50000", ids="50000")
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


class IOBehavior(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="navalart-skill-test-")
        self.addCleanup(self.temp.cleanup)
        self.d = Path(self.temp.name); self.base = self.d / "base.na"; self.cand = self.d / "candidate.na"
        fixture(self.base); fixture(self.cand, True)

    def test_unknown_shared_groups_and_actual_count(self):
        report = inspect_na(self.base)
        self.assertTrue(report["passed"])
        self.assertEqual(report["parts"], 2)  # Not max instanceId=50000.
        self.assertEqual(report["cross_group_shared_parts"], 1)
        result = compare_na(self.base, self.cand, max_parts=3, max_added=1, preserve_groups=True)
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["unchanged_original_parts"], 2)
        self.assertEqual(result["added_ids"], [70000])

    def test_missing_part_type_fails(self):
        tree = ET.parse(self.cand)
        del tree.find('./ship/part').attrib['id']
        tree.write(self.cand,encoding='utf-8')
        result = inspect_na(self.cand)
        self.assertFalse(result['passed'])
        self.assertTrue(any('missing native part type' in error for error in result['errors']))

    def test_new_unknown_mod_config_is_not_rounded_as_hull_data(self):
        tree = ET.parse(self.cand)
        part = ET.SubElement(tree.find('ship'),'part',id='40000',instanceId='80000',modname='other.namod')
        ET.SubElement(part,'data',tuning='0.123456789')
        ET.SubElement(part,'position',x='1',y='2',z='3')
        tree.write(self.cand,encoding='utf-8')
        result = compare_na(self.base,self.cand,max_added=2,preserve_groups=True)
        self.assertTrue(result['passed'],result)

    def test_optional_precision_policy_does_not_disable_scope_or_finite_checks(self):
        tree = ET.parse(self.cand)
        new = next(p for p in tree.findall('./ship/part') if p.get('instanceId')=='70000')
        new.find('position').set('x','0.123456789')
        tree.write(self.cand,encoding='utf-8')
        self.assertFalse(compare_na(self.base,self.cand)['passed'])
        self.assertTrue(compare_na(self.base,self.cand,new_decimals=None)['passed'])
        new.find('position').set('x','NaN')
        tree.write(self.cand,encoding='utf-8')
        self.assertFalse(compare_na(self.base,self.cand,new_decimals=None)['passed'])

    def test_unauthorized_change_and_numeric_precision(self):
        tree = ET.parse(self.cand)
        tree.find("./ship/part/position").set("x", "0.123456")
        tree.write(self.cand, encoding="utf-8")
        result = compare_na(self.base, self.cand)
        self.assertFalse(result["passed"])
        self.assertTrue(any("Unapproved changed" in e for e in result["errors"]))
        result = compare_na(self.base, self.cand, allow_changed=[2])
        self.assertFalse(result["passed"])
        self.assertTrue(any("decimal places" in e for e in result["errors"]))

    def test_group_orphan_and_duplicates_fail(self):
        tree = ET.parse(self.cand); tree.find("./ship/partGroups/group").set("ids", "2,999")
        tree.find("ship").append(copy.deepcopy(tree.find("./ship/part")))
        tree.write(self.cand, encoding="utf-8")
        report = inspect_na(self.cand)
        self.assertFalse(report["passed"])
        self.assertTrue(any("Duplicate" in e for e in report["errors"]))
        self.assertTrue(any("absent member" in e for e in report["errors"]))

    def test_paint_change_preserves_existing_high_precision_geometry(self):
        for p in [self.base, self.cand]:
            tree = ET.parse(p); tree.find("./ship/part/position").set("x", "0.123456789")
            tree.write(p, encoding="utf-8")
        tree = ET.parse(self.cand); ET.SubElement(tree.find("./ship/part"), "color", hex="717C83")
        tree.write(self.cand, encoding="utf-8")
        result = compare_na(self.base, self.cand, allow_changed=[2], max_added=1)
        self.assertTrue(result["passed"], result)

    def test_group_id_mapping_and_new_bad_reference(self):
        tree = ET.parse(self.cand); ship = tree.find("ship")
        ship.remove(next(p for p in ship.findall("part") if p.get("instanceId") == "50000"))
        for group in ship.findall("./partGroups/group"):
            group.set("ids", "2"); group.set("primary", "2")
        tree.write(self.cand, encoding="utf-8")
        result = compare_na(self.base, self.cand, allow_removed=[50000], id_map={50000: 2}, preserve_groups=True)
        self.assertTrue(result["passed"], result)
        tree = ET.parse(self.cand); tree.find("./ship/part").set("mirroredPartId", "99999")
        tree.write(self.cand, encoding="utf-8")
        result = compare_na(self.base, self.cand, allow_changed=[2], allow_removed=[50000])
        self.assertFalse(result["passed"])
        self.assertTrue(any("unresolved" in e for e in result["errors"]))

    def test_stale_publish_never_overwrites(self):
        before = self.base.read_bytes(); expected = hashlib.sha256(before).hexdigest()
        self.base.write_bytes(before + b"\n")
        current = self.base.read_bytes()
        with self.assertRaises(AuditError):
            publish(self.cand, self.base, expected, self.d / "stale-backup")
        self.assertEqual(self.base.read_bytes(), current)
        self.assertFalse((self.d / "stale-backup").exists())

    def test_backup_atomic_install_and_companion(self):
        before = self.base.read_bytes(); candidate = self.cand.read_bytes()
        image = self.d / "base.png"; image.write_bytes(b"fixture thumbnail")
        result = publish(self.cand, self.base, hashlib.sha256(before).hexdigest(), self.d / "backup", [image])
        self.assertTrue(result["passed"])
        self.assertEqual(self.base.read_bytes(), candidate)
        self.assertEqual((self.d / "backup/base.na").read_bytes(), before)
        self.assertEqual((self.d / "backup/base.png").read_bytes(), image.read_bytes())
        self.assertFalse(list(self.d.glob("*.pending")))
        with self.assertRaises(AuditError):
            publish(self.cand, self.base, hashlib.sha256(candidate).hexdigest(), self.d / "backup")

    def test_edit_during_preparation_is_not_overwritten(self):
        import publish_na
        before = self.base.read_bytes(); newer = before + b"\n<!-- concurrent user save -->\n"
        make_temporary = publish_na.tempfile.NamedTemporaryFile
        def user_edits(*args, **kwargs):
            self.base.write_bytes(newer)
            return make_temporary(*args, **kwargs)
        with mock.patch("publish_na.tempfile.NamedTemporaryFile", side_effect=user_edits):
            with self.assertRaises(AuditError):
                publish(self.cand, self.base, hashlib.sha256(before).hexdigest(), self.d / "race-backup")
        self.assertEqual(self.base.read_bytes(), newer)
        self.assertEqual((self.d / "race-backup/base.na").read_bytes(), before)
        self.assertFalse(list(self.d.glob("*.pending")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
