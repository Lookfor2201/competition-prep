import unittest
from sync_intake import sync, columns, profile
from response_review import assess, candidates


class Intake(unittest.TestCase):
    def setUp(self):
        self.a = ["001", "汽车", "一年级", "其他", "网联", "周三",
                  "", "感知", "测距", "0 未接触", "任务"] + [""]*10 + [
                  "网联｜视觉｜识别｜4｜作品", "冷静复查"]
        self.people, self.skills = [], []

    def run_one(self):
        return sync([(2,self.a,"2026-12-16 10:30")], self.people, self.skills,
                    {("网联","感知"), ("网联","视觉")}, lambda *args: None)

    def test_add_retry(self):
        self.assertEqual(self.run_one(),dict(new=1,skills=2,skipped=0,review={}))
        self.assertEqual(self.people[0][3:6],["2026/12/16","网联","测距、识别"])
        self.assertEqual(self.skills[0][4],"0")
        self.assertEqual(self.skills[0][10],"")
        self.skills.pop()
        self.assertEqual(self.run_one()["skills"],1)
        self.assertEqual(self.run_one()["skills"],0)
        self.assertEqual(len(self.people),1)

    def test_conflict(self):
        self.run_one()
        self.a[1]="另一专业"
        self.skills[0][10]="3"
        self.assertIn(2,self.run_one()["review"])
        self.assertEqual(self.skills[0][10],"3")
        self.assertEqual(self.people[0][1],"汽车")

    def test_blank(self):
        self.a[0]=""
        self.assertIn(2,self.run_one()["review"])
        self.assertFalse(self.people)

    def test_headers(self):
        q=["问题%02d"%i for i in range(23)]
        self.assertEqual(columns(["时间"]+q,q),list(range(1,24)))
        self.assertIsNone(columns(q[:-1],q))
        q.append("心理素质自评")
        self.assertEqual(columns(q,q)[-1],23)

    def test_review(self):
        r = profile(self.a+["5分 我检查了调整效果"],"")[0]+[""]*5
        self.assertEqual(r[10],"5")
        self.assertEqual(len(list(candidates([[],r]))),1)
        self.assertIn("优先复核",assess(r,r[7],"act","未提及")[3])
        self.assertIsNone(assess(r,"我很着急","action","着急")[1])
        with self.assertRaises(ValueError):
            assess(r,r[7],"act","紧张")
        r[15]="4"
        self.assertFalse(list(candidates([[],r])))
        self.assertEqual(profile(self.a+["无法判断（不计分）"],"")[0][10],"")


if __name__=="__main__":
    unittest.main()
