import unittest
from unittest.mock import patch
import training as t


class Training(unittest.TestCase):
    def setUp(self):
        self.skills=[t.s.SKILLS+t.EXTRA,["T","甲","类别","技能","2"]+[""]*15,
                     ["T","乙","类别","技能","0"]+[""]*15]
        self.logs=[t.LOG]

    def add(self,day,score,coach="",event="甲"):
        self.logs.append([str(len(self.logs)),"","T",f"2026/12/{day} 10:00","90",
                          event,"技能","实操","","测试",str(score),"验收通过","","",
                          coach,"教练" if coach else "","",""])

    def run_calc(self):
        return t.calculate(self.skills,self.logs,t.stamp("2026/12/16 22:00"))

    def test_initial(self):
        self.skills[1][15]="1"
        self.assertEqual(self.run_calc()[1][1][:2],["1","1"])
        self.assertEqual(self.run_calc()[1][2][:2],["0","0"])

    def test_session_counts(self):
        self.add(1,4)
        self.add(1,2,event="乙")
        self.add(2,0)
        self.add(3,3)
        self.logs[-1][16]="作废"
        self.add(4,3,event="未匹配")
        self.add(5,4)
        self.logs[-1][3]="2026/12/2 15:30"
        now=t.stamp("2026/12/31 22:00")
        states,_=t.calculate(self.skills,self.logs,now)
        skills=self.skills+[["X","甲","类别","技能"],["","","",""]]
        changes=list(t.session_counts(skills,self.logs,states,now))
        self.assertEqual(changes,[(1,20,3),(1,21,2),(2,20,1),(2,21,0),
                                  (3,20,0),(3,21,0)])

    def test_wps_training_import(self):
        header=["提交时间","填写ID","答题时间"]+t.QUESTIONS
        answer=["2026/12/16 15:10","abc","3秒","T","2026/12/16 14:00","60",
                "甲","技能","实操","WO1","完成调试","3 独立完成并达到要求",
                "验收通过","E1","复盘"]
        with patch.object(t.s,"sheets",return_value=[dict(isEmpty=False,colTo=14)]), \
             patch.object(t.s,"rows",return_value=[header,answer]):
            row,=t.read_source()
            self.assertEqual(len(row),len(t.LOG))
            self.assertEqual(row[0],next(t.read_source())[0])
            self.assertEqual(row[10],"3")
            self.logs.append(row)
            self.assertEqual(self.run_calc()[1][1][:3],["2","3","1"])

    def test_recent(self):
        for d,v in [(2,3),(4,4),(1,0),(3,3)]:
            self.add(d,v)
        self.assertEqual(self.run_calc()[1][1][:3],["2","3.33","4"])
        self.assertEqual(self.run_calc()[1][2][1],"0")

    def test_check(self):
        self.add(2,4,"0")
        self.add(2,4)
        self.add(4,3,event="未知")
        self.add(6,4)
        self.logs[-1][16]="作废"
        states,values=self.run_calc()
        self.assertEqual(values[1][:3],["2","0","1"])
        self.assertTrue(states[2].startswith("待核"))
        self.assertTrue(states[3].startswith("待核"))
        self.assertEqual(states[4],"已作废")

    def test_incomplete(self):
        self.add(17,2)
        self.add(5,"")
        self.add(3,4)
        self.logs[-1][11]=""
        self.assertEqual(self.run_calc()[1][1][2],"0")


if __name__=="__main__":
    unittest.main()
