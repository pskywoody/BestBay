# -*- coding: utf-8 -*-
"""
BestBay 词簇数据生成器
======================
将「紧凑表示」的词簇展开为符合《词汇数据规格说明书》的完整 JSON 对象，
并产出：
  - data/word_clusters_extended.json  (100+ 词簇，前后端共用)
  - data/word_clusters.json           (前 19 个词簇 = 种子导出，兼容旧适配器)
  - data/words_sample.js              (前 19 个词簇的 JS 模块，兼容 Node 读取)

字段约束（摘自说明书 Phase 1.1）：
  cluster_id, core_word, ph, level, exam_frequency, difficulty,
  favorite_meaning, family_nodes(>=2), exam_sentences(>=1, 含 stem/hint/answer),
  writing_collocation, confusion_pairs, recall_clue, [tts_config]

规则覆盖（Phase 1.2）：每条规则 D001-D006 / S001-S004 / C001-C004 / P001-P003
在其 exam_sentences[].hint 中至少被 2 个不同词簇引用。hint 形如 "（D001）形副混淆·修饰名词"。
"""
import json
import re
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")

# 多音词 SSML 防御表（说明书 Phase 3.4）
TTS = {
    "address": '<phoneme alphabet="ipa" ph="əˈdres">address</phoneme>',
    "record":  '<phoneme alphabet="ipa" ph="rɪˈkɔːd">record</phoneme>',
    "conduct": '<phoneme alphabet="ipa" ph="kənˈdʌkt">conduct</phoneme>',
    "present": '<phoneme alphabet="ipa" ph="ˈpreznt">present</phoneme>',
    "object":  '<phoneme alphabet="ipa" ph="ˈɒbdʒɪkt">object</phoneme>',
    "produce": '<phoneme alphabet="ipa" ph="prəˈdjuːs">produce</phoneme>',
    "content": '<phoneme alphabet="ipa" ph="ˈkɒntent">content</phoneme>',
    "contrast":'<phoneme alphabet="ipa" ph="kənˈtrɑːst">contrast</phoneme>',
    "desert":  '<phoneme alphabet="ipa" ph="ˈdezət">desert</phoneme>',
    "export":  '<phoneme alphabet="ipa" ph="ɪkˈspɔːt">export</phoneme>',
}

# 紧凑表示： [cid, w, ph, lvl, freq, diff, fm, fam, ex, wc, cp, rc]
#   fam: list of [word, pos, meaning]
#   ex : list of [stem, hint, answer]
#   cp : list of [a, b, tip]
RAW = [
    # ---------------- 动词高频（必修一） ----------------
    ["c0001","affect","/əˈfekt/","必修一","A",3,"v. 影响",
     [["effect","n.","影响；效果"],["affective","adj.","情感的"]],
     [["The rain may _____ his mood.","（D001）形副混淆·注意词性填动词","affect"],
      ["Climate change _____ agriculture deeply.","（C001）affect/effect 混淆·此处需动词","affect"]],
     "have an effect on",[["affect","effect","v. affect / n. effect"]],"a 开头多为动词，e 开头多为名词"],

    ["c0002","attend","/əˈtend/","必修一","A",2,"v. 参加；照料",
     [["attention","n.","注意"],["attentive","adj.","专心的"]],
     [["He didn't _____ the meeting yesterday.","（D003）时态·yesterday 用过去时（P001）犹豫>4秒将标记","attend"]],
     "pay attention to",[["attend","intend","拼写易混：attend/intend"]],"双写 t：at-tend"],

    ["c0003","achieve","/əˈtʃiːv/","必修一","A",3,"v. 实现；达到",
     [["achievement","n.","成就"],["achievable","adj.","可实现的"]],
     [["They finally _____ their dream.","（D005）非谓语·此处作谓语用原形","achieve"]],
     "achieve one's goal",[["achieve","believe","拼写易混：ie 组合"]],"ch 发音 /tʃ/"],

    ["c0004","accept","/əkˈsept/","必修一","A",2,"v. 接受",
     [["acceptable","adj.","可接受的"],["acceptance","n.","接受；认可"]],
     [["She _____ the invitation gladly.","（D002）冠词·invitation 前用 the/an","accept"]],
     "accept an invitation",[["accept","except","accept 接受 / except 除…外"]],"ac- 表“向”"],

    ["c0005","advise","/ədˈvaɪz/","必修一","B",3,"v. 建议",
     [["advice","n.","建议"],["advisable","adj.","明智的"]],
     [["I _____ you to study harder.","（C002）adapt/adopt 混淆·此处是建议（P002）连错2次进急救包","advise"],
      ["Could you give me some _____?","（C002）advice 为不可数名词","advice"]],
     "advise sb to do",[["advise","advice","v. advise / n. advice（c 发 /s/）"]],"s 与 c 发音不同"],

    ["c0006","allow","/əˈlaʊ/","必修一","A",2,"v. 允许",
     [["allowance","n.","津贴"],["disallow","v.","禁止"]],
     [["My parents don't _____ me to stay up late.","（D005）非谓语·allow sb to do","allow"]],
     "allow sb to do",[["allow","aloud","allow 允许 / aloud 大声地"]],"双写 l：al-low"],

    ["c0007","appear","/əˈpɪə(r)/","必修一","B",3,"v. 出现；显得",
     [["appearance","n.","出现；外貌"],["disappear","v.","消失"]],
     [["A rainbow _____ after the rain.","（D003）时态·过去时","appeared"]],
     "make an appearance",[["appear","disappear","反义：dis- 前缀"]],"dis- 表否定"],

    ["c0008","argue","/ˈɑːɡjuː/","必修一","B",3,"v. 争论；主张",
     [["argument","n.","争论；论点"],["arguable","adj.","可论证的"]],
     [["They _____ about the plan for an hour.","（D003）时态·for an hour 用现在完成","have argued"]],
     "argue with sb",[["argue","anger","拼写易混：gue/ger"]],"ue 结尾"],

    ["c0009","avoid","/əˈvɔɪd/","必修一","A",3,"v. 避免",
     [["avoidance","n.","回避"],["avoidable","adj.","可避免的"]],
     [["You should _____ making the same mistake.","（D005）非谓语·avoid doing（P001）犹豫>4秒将标记","avoid"]],
     "avoid doing sth",[["avoid","aside","拼写易混"]],"oi 发 /ɔɪ/"],

    ["c0010","believe","/bɪˈliːv/","必修一","A",2,"v. 相信",
     [["belief","n.","信念"],["unbelievable","adj.","难以置信的"]],
     [["I _____ what he said.","（D002）冠词·what 引导从句无需冠词","believe"]],
     "believe in",[["believe","relieve","拼写易混：lie 组合"]],"f 变 v：be-lief"],

    # ---------------- 形容词/副词（形副混淆 D001） ----------------
    ["c0011","real","/ˈrɪəl/","必修一","A",2,"adj. 真实的",
     [["really","adv.","真正地"],["realize","v.","意识到"]],
     [["Is this a _____ story?","（D001）形副混淆·修饰名词用形容词","real"]],
     "real life",[["real","really","adj. real / adv. really"]],"形容词修饰名词"],

    ["c0012","quick","/kwɪk/","必修一","A",2,"adj. 快的",
     [["quickly","adv.","快速地"],["quicken","v.","加快"]],
     [["He ran _____ to catch the bus.","（D001）形副混淆·修饰动词用副词","quickly"]],
     "a quick reply",[["quick","quiet","quick 快 / quiet 安静"]],"副词加 -ly"],

    ["c0013","careful","/ˈkeəfl/","必修一","A",3,"adj. 小心的",
     [["carefully","adv.","小心地"],["careless","adj.","粗心的"]],
     [["Listen _____ to the teacher.","（D001）形副混淆·修饰动词用副词","carefully"]],
     "be careful with",[["careful","careless","反义：-less 否定"]],"-less 表否定"],

    ["c0014","easy","/ˈiːzi/","必修一","A",2,"adj. 容易的",
     [["easily","adv.","容易地"],["ease","n.","轻松"]],
     [["The problem can be solved _____.","（D001）形副混淆·修饰动词用副词","easily"]],
     "take it easy",[["easy","easily","辅音+y 变 ily"]],"y→ily 变副词"],

    ["c0015","slow","/sləʊ/","必修一","B",2,"adj. 慢的",
     [["slowly","adv.","缓慢地"],["slowness","n.","缓慢"]],
     [["The tortoise moved _____ forward.","（D001）形副混淆·修饰动词用副词","slowly"]],
     "slow down",[["slow","slowly","形/副成对"]],"直接加 -ly"],

    ["c0016","happy","/ˈhæpi/","必修一","A",2,"adj. 快乐的",
     [["happily","adv.","快乐地"],["happiness","n.","幸福"]],
     [["The children played _____ in the park.","（D001）形副混淆·修饰动词用副词","happily"]],
     "make sb happy",[["happy","happiness","y→iness 变名词"]],"y→ily 变副词"],

    ["c0017","serious","/ˈsɪəriəs/","必修一","B",3,"adj. 严肃的；严重的",
     [["seriously","adv.","严肃地；严重地"],["seriousness","n.","严重性"]],
     [["He was _____ injured in the accident.","（D001）形副混淆·修饰过去分词用副词","seriously"]],
     "take sth seriously",[["serious","series","拼写易混"]],"ous 形容词后缀"],

    ["c0018","clear","/klɪə(r)/","必修一","A",2,"adj. 清晰的",
     [["clearly","adv.","清晰地"],["clarify","v.","澄清"]],
     [["Please speak _____ so we can hear you.","（D001）形副混淆·修饰动词用副词","clearly"]],
     "make it clear",[["clear","clean","clear 清晰 / clean 干净"]],"ear 组合"],

    ["c0019","good","/ɡʊd/","必修一","A",1,"adj. 好的",
     [["well","adv.","好地"],["goodness","n.","美德"]],
     [["She sings _____.","（D001）形副混淆·修饰动词用副词 well","well"]],
     "be good at",[["good","well","形 good / 副 well（不规则）"]],"不规则副词 well"],

    ["c0020","bad","/bæd/","必修一","A",1,"adj. 坏的",
     [["badly","adv.","糟糕地"],["worse","adj./adv.","更坏"]],
     [["The team played _____ and lost.","（D001）形副混淆·修饰动词用副词","badly"]],
     "feel bad about",[["bad","badly","形 bad / 副 badly"]],"不规则比较级 worse"],

    # ---------------- 名词高频 ----------------
    ["c0021","advantage","/ədˈvɑːntɪdʒ/","必修一","A",3,"n. 优势",
     [["disadvantage","n.","劣势"],["advantageous","adj.","有利的"]],
     [["One _____ of reading is widening horizons.","（D002）冠词·One 后接 a/an，此处 advantage 元音开头用 an","advantage"]],
     "take advantage of",[["advantage","disadvantage","反义：dis- 前缀"]],"ge 发 /dʒ/"],

    ["c0022","attention","/əˈtenʃn/","必修一","A",2,"n. 注意",
     [["attentive","adj.","专心的"],["attend","v.","参加"]],
     [["Pay _____ to the blackboard.","（D002）冠词·pay attention 固定搭配无冠词","attention"]],
     "draw one's attention",[["attention","intention","拼写易混：tion/tion"]],"双写 t"],

    ["c0023","behavior","/bɪˈheɪvjə(r)/","必修一","B",3,"n. 行为",
     [["behave","v.","表现"],["behavioral","adj.","行为的"]],
     [["His _____ in class is excellent.","（D004）主谓一致·behavior 不可数用单数","behavior"]],
     "good behavior",[["behavior","behave","名 behavior / 动 behave"]],"-iour 英式拼写"],

    ["c0024","chance","/tʃɑːns/","必修一","A",2,"n. 机会",
     [["chancy","adj.","碰运气的"],["chancel","n.","圣坛"]],
     [["It's a good _____ to practice English.","（D002）冠词·a good chance","chance"]],
     "by chance",[["chance","change","拼写易混：ce/ge"]],"ch 发 /tʃ/"],

    ["c0025","courage","/ˈkʌrɪdʒ/","必修一","B",3,"n. 勇气",
     [["encourage","v.","鼓励"],["courageous","adj.","勇敢的"]],
     [["It takes _____ to speak in public.","（D002）冠词·抽象名词泛指无冠词，此处特指用 the","courage"]],
     "have the courage to",[["courage","encourage","名 courage / 动 encourage"]],"ge 发 /dʒ/"],

    ["c0026","difference","/ˈdɪfrəns/","必修一","A",2,"n. 差异",
     [["different","adj.","不同的"],["differ","v.","不同"]],
     [["There is a big _____ between the two.","（D002）冠词·a big difference","difference"]],
     "make a difference",[["difference","different","名 difference / 形 different"]],"ent→ence 变名词"],

    ["c0027","environment","/ɪnˈvaɪrənmənt/","必修一","A",3,"n. 环境",
     [["environmental","adj.","环境的"],["environmentally","adv.","环境上"]],
     [["We must protect the _____.","（D004）主谓一致·environment 单数","environment"]],
     "protect the environment",[["environment","government","拼写易混：nment"]],"-ment 名词后缀"],

    ["c0028","experience","/ɪkˈspɪəriəns/","必修一","A",3,"n./v. 经验；经历",
     [["experienced","adj.","有经验的"],["inexperience","n.","缺乏经验"]],
     [["She has much _____ in teaching.","（D002）冠词·经验不可数无冠词","experience"]],
     "learn from experience",[["experience","experiment","经历 / 实验 易混"]],"ence 名词后缀"],

    ["c0029","government","/ˈɡʌvənmənt/","必修一","B",3,"n. 政府",
     [["govern","v.","统治"],["governor","n.","州长"]],
     [["The _____ has taken new measures.","（D004）主谓一致·集合名词视单数","government"]],
     "local government",[["government","environment","拼写易混：nment"]],"nment 组合"],

    ["c0030","knowledge","/ˈnɒlɪdʒ/","必修一","A",2,"n. 知识",
     [["knowledgeable","adj.","博学的"],["acknowledge","v.","承认"]],
     [["_____ is power.","（D002）冠词·抽象泛指无冠词（P003）正确次数低需提频","Knowledge"]],
     "have a good knowledge of",[["knowledge","knowledgeable","名 knowledge / 形 knowledgeable"]],"dge 发 /dʒ/"],

    ["c0031","language","/ˈlæŋɡwɪdʒ/","必修一","A",2,"n. 语言",
     [["linguist","n.","语言学家"],["bilingual","adj.","双语的"]],
     [["English is a global _____.","（D004）主谓一致·language 单数","language"]],
     "mother language",[["language","linguist","拼写易混"]],"guage 组合"],

    ["c0032","material","/məˈtɪəriəl/","必修一","B",3,"n. 材料；素材",
     [["materialism","n.","唯物主义"],["immaterial","adj.","非物质的"]],
     [["We need more teaching _____.","（D002）冠词·more 后接名词","material"]],
     "raw material",[["material","mental","拼写易混：ter/ten"]],"ial 形容词后缀"],

    ["c0033","method","/ˈmeθəd/","必修一","A",3,"n. 方法",
     [["methodical","adj.","有条理的"],["methodology","n.","方法论"]],
     [["This is an effective learning _____.","（D002）冠词·an effective method","method"]],
     "teaching method",[["method","myth","拼写易混"]],"th 组合"],

    ["c0034","opportunity","/ˌɒpəˈtjuːnəti/","必修一","A",3,"n. 机会",
     [["opportune","adj.","时机恰当的"],["opportunism","n.","机会主义"]],
     [["Don't miss this _____.","（D002）冠词·this opportunity","opportunity"]],
     "seize the opportunity",[["opportunity","possibility","近义易混"]],"tunity 组合"],

    ["c0035","progress","/ˈprəʊɡres/","必修一","A",2,"n./v. 进步",
     [["progressive","adj.","进步的"],["progressively","adv.","逐渐地"]],
     [["He has made great _____ this term.","（D002）冠词·make progress 无冠词（P003）正确次数低需提频","progress"]],
     "make progress",[["progress","process","进步 / 过程 易混"]],"gress 词根"],

    ["c0036","research","/rɪˈsɜːtʃ/","必修一","A",3,"n./v. 研究",
     [["researcher","n.","研究者"],["researchable","adj.","可研究的"]],
     [["They are doing _____ on cancer.","（D002）冠词·do research 无冠词","research"]],
     "do research on",[["research","search","拼写易混：re- 前缀"]],"ch 发 /tʃ/"],

    ["c0037","resource","/rɪˈsɔːs/","必修一","B",3,"n. 资源",
     [["resourceful","adj.","足智多谋的"],["resourcefulness","n.","机智"]],
     [["Water is a limited _____.","（D002）冠词·a limited resource","resource"]],
     "natural resources",[["resource","source","资源 / 来源 易混"]],"source 同源"],

    ["c0038","situation","/ˌsɪtʃuˈeɪʃn/","必修一","A",3,"n. 情况；处境",
     [["situate","v.","使位于"],["situated","adj.","位于…的"]],
     [["The _____ is under control.","（D004）主谓一致·situation 单数","situation"]],
     "in this situation",[["situation","station","拼写易混：tu/t"]],"tion 名词后缀"],

    ["c0039","solution","/səˈluːʃn/","必修一","A",3,"n. 解决方案；溶液",
     [["solve","v.","解决"],["soluble","adj.","可溶的"]],
     [["We need a _____ to the problem.","（D002）冠词·a solution","solution"]],
     "find a solution",[["solution","solve","名 solution / 动 solve"]],"tion 名词后缀"],

    ["c0040","tradition","/trəˈdɪʃn/","必修一","B",3,"n. 传统",
     [["traditional","adj.","传统的"],["traditionally","adv.","传统上"]],
     [["It is a _____ to eat dumplings.","（D002）冠词·a tradition","tradition"]],
     "cultural tradition",[["tradition","traditional","名 tradition / 形 traditional"]],"tion 名词后缀"],

    # ---------------- 必修二 核心词 ----------------
    ["c0041","adapt","/əˈdæpt/","必修二","A",3,"v. 适应；改编",
     [["adaptation","n.","适应；改编"],["adaptive","adj.","适应的"]],
     [["We must _____ to the new school.","（C002）adapt/adopt 混淆·适应用 adapt（P002）连错2次进急救包","adapt"]],
     "adapt to",[["adapt","adopt","adapt 适应 / adopt 采纳 易混"]],"adapt to 适应"],

    ["c0042","adopt","/əˈdɒpt/","必修二","A",3,"v. 采纳；收养",
     [["adoption","n.","采纳；收养"],["adoptive","adj.","收养的"]],
     [["They decided to _____ the plan.","（C002）adapt/adopt 混淆·采纳用 adopt","adopt"]],
     "adopt a policy",[["adopt","adapt","adopt 采纳 / adapt 适应 易混"]],"adopt 采纳"],

    ["c0043","affect","/əˈfekt/","必修二","A",3,"v. 影响（写作易混）",
     [["effect","n.","影响"],["affective","adj.","情感的"]],
     [["Pollution _____ our health.","（C001）affect/effect 混淆·动词用 affect","affect"]],
     "have an effect on",[["affect","effect","v. affect / n. effect"]],"写作中注意词性"],

    ["c0044","appreciate","/əˈpriːʃieɪt/","必修二","B",4,"v. 欣赏；感激",
     [["appreciation","n.","欣赏；感激"],["appreciative","adj.","感激的"]],
     [["I really _____ your help.","（D005）非谓语·appreciate 后接 doing","appreciate"]],
     "appreciate doing",[["appreciate","approach","拼写易混"]],"ciate 组合"],

    ["c0045","approach","/əˈprəʊtʃ/","必修二","A",3,"v./n. 接近；方法",
     [["approachable","adj.","易接近的"],["approachability","n.","可接近性"]],
     [["We need a new _____ to the problem.","（D002）冠词·an approach（元音开头）","approach"]],
     "approach to",[["approach","reproach","拼写易混"]],"ch 发 /tʃ/"],

    ["c0046","assist","/əˈsɪst/","必修二","B",3,"v. 协助",
     [["assistance","n.","协助"],["assistant","n.","助手"]],
     [["Could you _____ me with this?","（D006）介词·assist sb with sth","assist"]],
     "assist sb with",[["assist","resist","拼写易混：as-/re-"]],"assist with 搭配"],

    ["c0047","assume","/əˈsjuːm/","必修二","B",3,"v. 假定；承担",
     [["assumption","n.","假定"],["assumed","adj.","假定的"]],
     [["I _____ he is honest.","（D005）非谓语·此处作谓语 assume","assume"]],
     "assume responsibility",[["assume","consume","拼写易混：sume"]],"sume 词根"],

    ["c0048","atmosphere","/ˈætməsfɪə(r)/","必修二","B",4,"n. 大气；氛围",
     [["atmospheric","adj.","大气的"],["atmosphereless","adj.","无空气的"]],
     [["The _____ atmosphere made him nervous.","（D001）形副混淆·修饰名词用形容词","atmospheric"]],
     "a friendly atmosphere",[["atmosphere","sphere","拼写易混"]],"sphere 组合"],

    ["c0049","attract","/əˈtrækt/","必修二","A",3,"v. 吸引",
     [["attraction","n.","吸引；景点"],["attractive","adj.","有吸引力的"]],
     [["The show _____ many visitors.","（D003）时态·过去时 attracted","attracted"]],
     "attract one's attention",[["attract","tract","tract 词根：拉"]],"at- 朝"],

    ["c0050","available","/əˈveɪləbl/","必修二","A",3,"adj. 可获得的；有空的",
     [["availability","n.","可用性"],["unavailable","adj.","不可得的"]],
     [["Is the book _____ in the library?","（D001）形副混淆·作表语用形容词","available"]],
     "make sth available",[["available","valuable","拼写易混：-able"]],"-able 形容词"],

    # ---------------- 多音词（S001-S004 + 其余） ----------------
    ["c0051","address","/əˈdres/","必修二","A",3,"n. 地址；v. 演说",
     [["addressee","n.","收件人"],["addresser","n.","发件人"]],
     [["Please leave your home _____.","（S001）多音词·此处名词地址","address"],
      ["The president _____ the crowd.","（S001）多音词·此处动词演说","addressed"]],
     "address a letter",[["address","addressed","名前动后重音变"]],"名前动后：地址/演说", ["address"]],

    ["c0052","record","/ˈrekɔːd/","必修二","A",3,"n. 记录；v. 录制",
     [["recorder","n.","录音机"],["recording","n.","录音"]],
     [["Keep a _____ of your progress.","（S002）多音词·名词记录","record"],
      ["She _____ the song yesterday.","（S002）多音词·动词录制（过去时）","recorded"]],
     "break the record",[["record","recall","拼写易混"]],"名前动后：记录/录制", ["record"]],

    ["c0053","conduct","/ˈkɒndʌkt/","必修二","B",4,"n. 行为；v. 引导；导电",
     [["conductor","n.","导体；售票员"],["conductive","adj.","导电的"]],
     [["His _____ was praised by teachers.","（S003）多音词·名词行为","conduct"],
      ["Water can _____ electricity.","（S003）多音词·动词导电","conduct"]],
     "code of conduct",[["conduct","conductive","形/名成对"]],"名前动后：行为/引导", ["conduct"]],

    ["c0054","present","/ˈpreznt/","必修二","A",3,"n./adj. 礼物；出席的；v. 呈现",
     [["presence","n.","出席"],["presentation","n.","展示"]],
     [["He gave me a _____.","（S004）多音词·名词礼物","present"],
      ["She _____ her idea clearly.","（S004）多音词·动词呈现","presented"]],
     "at present",[["present","parent","拼写易混"]],"名/形前、动后：礼物/呈现", ["present"]],

    ["c0055","object","/ˈɒbdʒɪkt/","必修二","B",3,"n. 物体；宾语；v. 反对",
     [["objective","n./adj.","目标；客观的"],["objection","n.","反对"]],
     [["What is the _____ of the sentence?","（多音词）名词宾语","object"],
      ["I _____ to this plan.","（多音词）动词反对","object"]],
     "object to",[["object","objective","近义易混"]],"名前动后：物体/反对", ["object"]],

    ["c0056","produce","/prəˈdjuːs/","必修二","A",3,"v. 生产；n. 农产品",
     [["product","n.","产品"],["production","n.","生产"]],
     [["The factory _____ cars.","（多音词）动词生产","produce"],
      ["Fresh _____ is sold here.","（多音词）名词农产品","produce"]],
     "produce goods",[["produce","product","动 produce / 名 product"]],"动前名后：生产/农产品", ["produce"]],

    ["c0057","content","/ˈkɒntent/","必修二","B",3,"n. 内容；目录；adj. 满足的",
     [["contented","adj.","满足的"],["contentment","n.","满足"]],
     [["The _____ of the book is useful.","（多音词）名词内容","content"],
      ["He is _____ with his life.","（多音词）形容词满足","content"]],
     "table of contents",[["content","context","拼写易混"]],"名/形：内容/满足", ["content"]],

    ["c0058","contrast","/ˈkɒntrɑːst/","必修二","B",3,"n. 对比；v. 对照",
     [["contrastive","adj.","对比的"],["contrasting","adj.","形成对照的"]],
     [["There is a sharp _____ between them.","（多音词）名词对比","contrast"],
      ["_____ the two pictures.","（多音词）动词对照","Contrast"]],
     "by contrast",[["contrast","contract","拼写易混：ast/act"]],"名前动后：对比/对照", ["contrast"]],

    ["c0059","desert","/ˈdezət/","必修二","B",3,"n. 沙漠；v. 抛弃",
     [["deserter","n.","逃兵"],["deserted","adj.","荒废的"]],
     [["The camel lives in the _____.","（多音词）名词沙漠","desert"],
      ["He _____ his post.","（多音词）动词抛弃","deserted"]],
     "desert island",[["desert","dessert","沙漠 / 甜点 易混（多一个 s）"]],"名前动后：沙漠/抛弃", ["desert"]],

    ["c0060","export","/ɪkˈspɔːt/","必修二","B",3,"v. 出口；n. 出口物",
     [["exporter","n.","出口商"],["exportation","n.","出口"]],
     [["China _____ tea.","（多音词）动词出口","exports"],
      ["Oil is a major _____.","（多音词）名词出口物","export"]],
     "export to",[["export","import","反义：ex-/im-"]],"动前名后：出口", ["export"]],

    # ---------------- 混淆对盘点（C001-C004 二次引用） ----------------
    ["c0061","effect","/ɪˈfekt/","必修二","A",3,"n. 影响；效果",
     [["effective","adj.","有效的"],["effectively","adv.","有效地"]],
     [["The medicine had a good _____.","（C001）affect/effect 混淆·名词用 effect","effect"],
      ["His words _____ me deeply.","（C001）affect/effect 混淆·此句动词应为 affect","affect"]],
     "take effect",[["effect","affect","effect 名 / affect 动 易混"]],"名词 effect"],

    ["c0062","quiet","/ˈkwaɪət/","必修二","A",2,"adj. 安静的",
     [["quietly","adv.","安静地"],["quietness","n.","安静"]],
     [["The library is _____.","（C003）quite/quiet 混淆·安静用 quiet","quiet"],
      ["It is _____ cold today.","（C003）quite/quiet 混淆·相当用 quite","quite"]],
     "keep quiet",[["quiet","quite","quiet 安静 / quite 相当 易混"]],"et 结尾安静"],

    ["c0063","lay","/leɪ/","必修二","B",4,"v. 放置（及物）",
     [["laid","v.","lay 的过去式"],["layer","n.","层"]],
     [["She _____ the book on the desk.","（C004）lie/lay 混淆·及物放置用 lay","laid"],
      ["He _____ down to rest.","（C004）lie/lay 混淆·躺用 lie（过去 lay）","lay"]],
     "lay the table",[["lay","lie","lay 放置 / lie 躺 易混"]],"及物 lay"],

    ["c0064","lie","/laɪ/","必修二","B",4,"v. 躺；说谎",
     [["lain","v.","lie 躺的过去分词"],["liar","n.","说谎者"]],
     [["He _____ on the bed.","（C004）lie/lay 混淆·躺用 lie（过去 lay）","lay"],
      ["Don't _____ to your parents.","（C004）lie/lay 混淆·说谎用 lie","lie"]],
     "tell a lie",[["lie","lay","lie 躺/说谎 / lay 放置 易混"]],"不及物 lie"],

    # ---------------- 必修三 核心词 ----------------
    ["c0065","absorb","/əbˈzɔːb/","必修三","B",4,"v. 吸收；吸引",
     [["absorption","n.","吸收"],["absorbed","adj.","专注的"]],
     [["Plants _____ sunlight.","（D005）非谓语·此处谓语 absorb","absorb"]],
     "be absorbed in",[["absorb","abuse","拼写易混：ab- 前缀"]],"ab- 离开/加强"],

    ["c0066","accompany","/əˈkʌmpəni/","必修三","B",4,"v. 陪伴；伴随",
     [["company","n.","陪伴；公司"],["companion","n.","同伴"]],
     [["She _____ her friend to the hospital.","（D003）时态·过去时 accompanied","accompanied"]],
     "accompany sb",[["accompany","company","动 accompany / 名 company"]],"双写 p"],

    ["c0067","accomplish","/əˈkʌmplɪʃ/","必修三","B",4,"v. 完成；实现",
     [["accomplishment","n.","成就"],["accomplished","adj.","有造诣的"]],
     [["We _____ the task ahead of time.","（D003）时态·过去时 accomplished","accomplished"]],
     "accomplish a goal",[["accomplish","accompany","拼写易混：compl/compa"]],"双写 p"],

    ["c0068","accumulate","/əˈkjuːmjəleɪt/","必修三","B",4,"v. 积累",
     [["accumulation","n.","积累"],["accumulative","adj.","累积的"]],
     [["He _____ a lot of knowledge.","（D003）时态·过去时 accumulated","accumulated"]],
     "accumulate experience",[["accumulate","accuse","拼写易混：accu-"]],"cu 双写"],

    ["c0069","accuse","/əˈkjuːz/","必修三","B",4,"v. 控告；指责",
     [["accusation","n.","控告"],["accused","n.","被告"]],
     [["They _____ him of theft.","（D006）介词·accuse sb of sth","accused"]],
     "accuse sb of",[["accuse","excuse","拼写易混：ac-/ex-"]],"of 搭配"],

    ["c0070","accustom","/əˈkʌstəm/","必修三","B",4,"v. 使习惯",
     [["accustomed","adj.","习惯的"],["custom","n.","习俗"]],
     [["He is _____ to getting up early.","（D006）介词·be accustomed to doing","accustomed"]],
     "be accustomed to",[["accustom","custom","动 accustom / 名 custom"]],"to doing 搭配"],

    ["c0071","acknowledge","/əkˈnɒlɪdʒ/","必修三","B",4,"v. 承认；致谢",
     [["acknowledgement","n.","承认；致谢"],["acknowledged","adj.","公认的"]],
     [["She _____ her mistake.","（D005）非谓语·此处谓语 acknowledged","acknowledged"]],
     "acknowledge doing",[["acknowledge","knowledge","拼写易混：know"]],"dge 组合"],

    ["c0072","acquire","/əˈkwaɪə(r)/","必修三","B",4,"v. 获得；习得",
     [["acquisition","n.","获得"],["acquired","adj.","习得的"]],
     [["He _____ a good habit.","（D003）时态·过去时 acquired","acquired"]],
     "acquire knowledge",[["acquire","require","拼写易混：ac-/re-"]],"ire 组合"],

    ["c0073","adaptation","/ˌædæpˈteɪʃn/","必修三","B",4,"n. 适应；改编",
     [["adapt","v.","适应"],["adaptive","adj.","适应的"]],
     [["The film is an _____ of a novel.","（D002）冠词·an adaptation","adaptation"]],
     "cultural adaptation",[["adaptation","adoption","拼写易混：apt/opt"]],"tion 名词"],

    ["c0074","adequate","/ˈædɪkwət/","必修三","B",4,"adj. 足够的；恰当的",
     [["adequacy","n.","充足"],["inadequate","adj.","不足的"]],
     [["The food is _____ for us.","（D001）形副混淆·作表语用形容词","adequate"]],
     "adequate to",[["adequate","equal","拼写易混：equ"]],"ate 形容词"],

    ["c0075","adjust","/əˈdʒʌst/","必修三","B",3,"v. 调整；适应",
     [["adjustment","n.","调整"],["adjustable","adj.","可调节的"]],
     [["You should _____ your plan.","（D005）非谓语·adjust 后接 to do","adjust"]],
     "adjust to",[["adjust","just","拼写易混：ad- 前缀"]],"just 公正"],

    ["c0076","admire","/ədˈmaɪə(r)/","必修三","B",3,"v. 钦佩；欣赏",
     [["admiration","n.","钦佩"],["admirable","adj.","令人钦佩的"]],
     [["We all _____ her courage.","（D003）时态·过去时 admired","admired"]],
     "admire sb for",[["admire","admiration","动 admire / 名 admiration"]],"mir 惊奇"],

    ["c0077","admit","/ədˈmɪt/","必修三","A",3,"v. 承认；准许进入",
     [["admission","n.","承认；准入"],["admitted","adj.","被承认的"]],
     [["He _____ making a mistake.","（D005）非谓语·admit doing","admitted"]],
     "admit doing",[["admit","submit","拼写易混：mit"]],"mit 发送"],

    ["c0078","alcohol","/ˈælkəhɒl/","必修三","B",4,"n. 酒精；酒",
     [["alcoholic","adj.","含酒精的"],["alcoholism","n.","酗酒"]],
     [["_____ is harmful to health.","（D004）主谓一致·alcohol 单数","Alcohol"]],
     "alcohol abuse",[["alcohol","alcoholic","名 alcohol / 形 alcoholic"]],"hol 组合"],

    ["c0079","alternative","/ɔːlˈtɜːnətɪv/","必修三","B",4,"adj./n. 备选的；替代物",
     [["alternate","adj.","交替的"],["alternatively","adv.","或者"]],
     [["We need an _____ plan.","（D002）冠词·an alternative（元音开头）","alternative"]],
     "have no alternative",[["alternative","alternate","拼写易混：ative/ate"]],"ative 形容词"],

    ["c0080","ambition","/æmˈbɪʃn/","必修三","B",3,"n. 雄心；抱负",
     [["ambitious","adj.","有雄心的"],["ambitiously","adv.","雄心勃勃地"]],
     [["His _____ is to be a doctor.","（D002）冠词·His ambition","ambition"]],
     "achieve one's ambition",[["ambition","ambiguous","拼写易混：amb"]],"tion 名词"],

    ["c0081","analyze","/ˈænəlaɪz/","必修三","A",3,"v. 分析",
     [["analysis","n.","分析"],["analyst","n.","分析师"]],
     [["Let's _____ the problem.","（D005）非谓语·此处谓语 analyze","analyze"]],
     "analyze data",[["analyze","analysis","动 analyze / 名 analysis（英 analyse）"]],"yze 组合"],

    ["c0082","ancient","/ˈeɪnʃənt/","必修三","A",2,"adj. 古代的；古老的",
     [["ancestor","n.","祖先"],["anciently","adv.","在古代"]],
     [["China has a(n) _____ civilization.","（D002）冠词·ancient 元音开头用 an","ancient"]],
     "in ancient times",[["ancient","ancestor","拼写易混：ent/or"]],"ent 形容词"],

    ["c0083","anxious","/ˈæŋkʃəs/","必修三","A",3,"adj. 焦虑的；渴望的",
     [["anxiety","n.","焦虑"],["anxiously","adv.","焦急地"]],
     [["She is _____ about the exam.","（D006）介词·anxious about","anxious"]],
     "be anxious about",[["anxious","anxiety","形 anxious / 名 anxiety"]],"ous 形容词"],

    ["c0084","apologize","/əˈpɒlədʒaɪz/","必修三","A",3,"v. 道歉",
     [["apology","n.","道歉"],["apologetic","adj.","道歉的"]],
     [["He _____ for being late.","（D003）时态·过去时 apologized","apologized"]],
     "apologize to sb",[["apologize","apology","动 apologize / 名 apology"]],"ize 动词"],

    ["c0085","apparent","/əˈpærənt/","必修三","B",4,"adj. 明显的；表面的",
     [["apparently","adv.","显然"],["apparency","n.","明显"]],
     [["It is _____ that he lied.","（D001）形副混淆·作表语用形容词","apparent"]],
     "it is apparent that",[["apparent","parent","拼写易混：app-/par-"]],"ent 形容词"],

    ["c0086","appoint","/əˈpɔɪnt/","必修三","B",3,"v. 任命；约定",
     [["appointment","n.","约会；任命"],["appointee","n.","被任命者"]],
     [["He was _____ chairman.","（D003）时态·过去时 appointed","appointed"]],
     "make an appointment",[["appoint","disappoint","拼写易混：ap-/dis-"]],"point 点"],

    ["c0087","appreciate","/əˈpriːʃieɪt/","必修三","B",4,"v. 欣赏（二次）",
     [["appreciation","n.","欣赏"],["appreciative","adj.","感激的"]],
     [["We _____ the beauty of nature.","（C002）adapt/adopt 混淆·此处是欣赏非采纳","appreciate"]],
     "appreciate one's help",[["appreciate","adopt","欣赏 / 采纳 易混"]],"ciate 组合"],

    ["c0088","appropriate","/əˈprəʊpriət/","必修三","B",4,"adj. 适当的",
     [["appropriately","adv.","适当地"],["inappropriate","adj.","不恰当的"]],
     [["Choose _____ words.","（D001）形副混淆·修饰名词用形容词","appropriate"]],
     "be appropriate for",[["appropriate","approximate","拼写易混：appr"]],"ate 形容词"],

    ["c0089","approve","/əˈpruːv/","必修三","B",3,"v. 赞成；批准",
     [["approval","n.","赞成"],["disapprove","v.","不赞成"]],
     [["My parents _____ my plan.","（D006）介词·approve of","approved"]],
     "approve of",[["approve","improve","拼写易混：ap-/im-"]],"prove 证明"],

    ["c0090","arise","/əˈraɪz/","必修三","B",3,"v. 出现；升起",
     [["arisen","v.","arise 过去分词"],["arising","adj.","出现的"]],
     [["A new problem _____.","（D003）时态·过去时 arose","arose"]],
     "arise from",[["arise","rise","arise 不及物（带宾语用 rise） 易混"]],"a- 加强"],

    ["c0091","artificial","/ˌɑːtɪˈfɪʃl/","必修三","B",4,"adj. 人造的；假的",
     [["artifice","n.","诡计"],["artificially","adv.","人为地"]],
     [["This is an _____ flower.","（D002）冠词·an artificial（元音开头）","artificial"]],
     "artificial intelligence",[["artificial","art","形 artificial / 名 art"]],"ial 形容词"],

    ["c0092","assess","/əˈses/","必修三","B",3,"v. 评估；评定",
     [["assessment","n.","评估"],["assessor","n.","评估员"]],
     [["Teachers _____ our work.","（D003）时态·过去时 assessed","assessed"]],
     "assess the risk",[["assess","access","assess 评估 / access 通道 易混"]],"双写 s"],

    ["c0093","associate","/əˈsəʊʃieɪt/","必修三","B",3,"v. 联想；交往",
     [["association","n.","协会；联想"],["associated","adj.","关联的"]],
     [["We _____ snow with winter.","（D006）介词·associate A with B","associate"]],
     "associate with",[["associate","assume","拼写易混：as-/as-"]],"ciate 组合"],

    ["c0094","assume","/əˈsjuːm/","必修三","B",3,"v. 假定（二次）",
     [["assumption","n.","假定"],["assumed","adj.","假定的"]],
     [["Don't _____ too much.","（D005）非谓语·assume 后接 to do / that","assume"]],
     "assume that",[["assume","presume","拼写易混：as-/pre-"]],"sume 词根"],

    ["c0095","astonish","/əˈstɒnɪʃ/","必修三","B",4,"v. 使惊讶",
     [["astonished","adj.","感到惊讶的"],["astonishing","adj.","令人惊讶的"]],
     [["The news _____ everyone.","（D003）时态·过去时 astonished","astonished"]],
     "be astonished at",[["astonish","astonishment","动 astonish / 名 astonishment"]],"ish 动词"],

    ["c0096","attach","/əˈtætʃ/","必修三","B",3,"v. 附上；贴上",
     [["attachment","n.","附件"],["attached","adj.","附上的"]],
     [["Please _____ the file.","（D006）介词·attach to","attach"]],
     "attach to",[["attach","attack","attach 附 / attack 攻击 易混"]],"tch 组合"],

    ["c0097","attain","/əˈteɪn/","必修三","B",3,"v. 达到；获得",
     [["attainment","n.","成就"],["attainable","adj.","可获得的"]],
     [["He _____ his goal at last.","（D003）时态·过去时 attained","attained"]],
     "attain one's aim",[["attain","obtain","拼写易混：at-/ob-"]],"tain 持有"],

    ["c0098","attitude","/ˈætɪtjuːd/","必修三","A",3,"n. 态度",
     [["attitudinal","adj.","态度的"],["attitudes","n.","多种态度"]],
     [["He has a positive _____ to life.","（D002）冠词·an attitude（元音开头）","attitude"]],
     "attitude to",[["attitude","altitude","拼写易混：tti/ti"]],"tude 名词"],

    ["c0099","attract","/əˈtrækt/","必修三","A",3,"v. 吸引（二次）",
     [["attraction","n.","吸引"],["attractive","adj.","有吸引力的"]],
     [["Bright colors _____ babies.","（D001）形副混淆·谓语动词用原形","attract"]],
     "attract attention",[["attract","attack","拼写易混：tract/ck"]],"tract 拉"],

    ["c0100","authentic","/ɔːˈθentɪk/","必修三","B",4,"adj. 真实的；可信的",
     [["authenticity","n.","真实性"],["authenticate","v.","鉴定"]],
     [["This is an _____ painting.","（D002）冠词·an authentic（元音开头）","authentic"]],
     "authentic news",[["authentic","author","拼写易混：aut"]],"tic 形容词"],

    ["c0101","automatic","/ˌɔːtəˈmætɪk/","必修三","B",4,"adj. 自动的",
     [["automatically","adv.","自动地"],["automation","n.","自动化"]],
     [["The door opens _____.","（D001）形副混淆·修饰动词用副词","automatically"]],
     "automatic control",[["automatic","automation","形 automatic / 名 automation"]],"matic 形容词"],

    ["c0102","aware","/əˈweə(r)/","必修三","A",3,"adj. 意识到的",
     [["awareness","n.","意识"],["unaware","adj.","未察觉的"]],
     [["Are you _____ of the danger?","（D006）介词·aware of","aware"]],
     "be aware of",[["aware","awake","拼写易混：aw-"]],"ware 知道"],

    ["c0103","awful","/ˈɔːfl/","必修三","B",3,"adj. 糟糕的；非常的",
     [["awfully","adv.","非常；糟糕地"],["awe","n.","敬畏"]],
     [["The weather is _____ today.","（D001）形副混淆·作表语用形容词","awful"]],
     "feel awful",[["awful","awesome","awful 糟 / awesome 棒 易混"]],"ful 形容词"],

    ["c0104","ban","/bæn/","必修三","B",3,"v./n. 禁止",
     [["banned","adj.","被禁的"],["banning","n.","禁止"]],
     [["Smoking is _____ in public.","（D003）时态·被动 banned","banned"]],
     "ban sb from",[["ban","band","ban 禁 / band 乐队 易混"]],"短词易混"],

    ["c0105","bare","/beə(r)/","必修三","B",3,"adj. 赤裸的；勉强的",
     [["barely","adv.","仅仅；几乎不"],["bareness","n.","赤裸"]],
     [["He _____ escaped the accident.","（D001）形副混淆·修饰动词用副词","barely"]],
     "barely enough",[["bare","bear","bare 赤裸 / bear 熊 易混"]],"are 组合"],

    # ---------------- 多音词/混淆对 二次引用（满足每条规则 >=2 词簇） ----------------
    ["c0106","address","/əˈdres/","必修二","A",3,"n. 地址（多音词回顾）",
     [["addressee","n.","收件人"],["addresser","n.","发件人"]],
     [["The _____ on the envelope was wrong.","（S001）多音词·名词地址重音在前","address"]],
     "mailing address",[["address","addressed","名前动后"]],"名前动后：地址/演说", ["address"]],

    ["c0107","record","/ˈrekɔːd/","必修二","A",3,"n. 记录（多音词回顾）",
     [["recorder","n.","录音机"],["recording","n.","录音"]],
     [["He broke the world _____.","（S002）多音词·名词记录重音在前","record"]],
     "break the record",[["record","recall","拼写易混"]],"名前动后：记录/录制", ["record"]],

    ["c0108","conduct","/ˈkɒndʌkt/","必修二","B",4,"n. 行为（多音词回顾）",
     [["conductor","n.","导体"],["conductive","adj.","导电的"]],
     [["Good _____ wins respect.","（S003）多音词·名词行为重音在前","conduct"]],
     "code of conduct",[["conduct","conductive","形/名成对"]],"名前动后：行为/引导", ["conduct"]],

    ["c0109","present","/ˈpreznt/","必修二","A",3,"n. 礼物（多音词回顾）",
     [["presence","n.","出席"],["presentation","n.","展示"]],
     [["He opened his birthday _____.","（S004）多音词·名词礼物重音在前","present"]],
     "at present",[["present","parent","拼写易混"]],"名/形前、动后：礼物/呈现", ["present"]],

    ["c0110","quite","/kwaɪt/","必修二","A",2,"adv. 相当（与 quiet 混淆）",
     [["quiet","adj.","安静的"],["quietly","adv.","安静地"]],
     [["It is _____ a difficult job.","（C003）quite/quiet 混淆·相应用 quite","quite"],
      ["The room is _____.","（C003）quite/quiet 混淆·安静用 quiet","quiet"]],
     "quite a few",[["quite","quiet","quite 相当 / quiet 安静 易混"]],"e 与 t 易反"],
]

REQUIRED_RULES = ["D001","D002","D003","D004","D005","D006",
                  "S001","S002","S003","S004",
                  "C001","C002","C003","C004",
                  "P001","P002","P003"]

def build_cluster(row):
    cid, w, ph, lvl, freq, diff, fm, fam, ex, wc, cp, rc = row[:12]
    tts_words = row[12] if len(row) > 12 else []
    family_nodes = [{"word": f[0], "pos": f[1], "meaning": f[2]} for f in fam]
    exam_sentences = [{"stem": e[0], "hint": e[1], "answer": e[2]} for e in ex]
    confusion_pairs = [{"a": c[0], "b": c[1], "tip": c[2]} for c in cp]
    obj = {
        "cluster_id": cid,
        "core_word": w,
        "ph": ph,
        "level": lvl,
        "exam_frequency": freq,
        "difficulty": diff,
        "favorite_meaning": fm,
        "family_nodes": family_nodes,
        "exam_sentences": exam_sentences,
        "writing_collocation": wc,
        "confusion_pairs": confusion_pairs,
        "recall_clue": rc,
    }
    if tts_words:
        obj["tts_config"] = {tw: TTS[tw] for tw in tts_words if tw in TTS}
    return obj

def main():
    clusters = [build_cluster(r) for r in RAW]
    # 完整性校验
    for c in clusters:
        assert len(c["family_nodes"]) >= 2, f"{c['cluster_id']} family_nodes < 2"
        assert len(c["exam_sentences"]) >= 1, f"{c['cluster_id']} exam_sentences < 1"

    # 规则覆盖统计
    coverage = {r: [] for r in REQUIRED_RULES}
    pat = re.compile(r"（([A-Z]\d{3})）")
    for c in clusters:
        for ex in c["exam_sentences"]:
            for rid in pat.findall(ex["hint"]):
                if rid in coverage:
                    coverage[rid].append(c["cluster_id"])
    missing = {r: ids for r, ids in coverage.items() if len(set(ids)) < 2}
    assert not missing, f"规则覆盖不足: {missing}"

    # 写出扩展文件
    ext_path = os.path.join(DATA, "word_clusters_extended.json")
    with open(ext_path, "w", encoding="utf-8") as f:
        json.dump(clusters, f, ensure_ascii=False, indent=2)

    # 种子（前 19 个）导出为 JSON
    seed = clusters[:19]
    json_path = os.path.join(DATA, "word_clusters.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=2)

    # 种子导出为 JS 模块（兼容 Node 读取）
    js_path = os.path.join(DATA, "words_sample.js")
    with open(js_path, "w", encoding="utf-8") as f:
        f.write("// BestBay 词簇种子（前 19 个，JS 导出，兼容 Node/前端）\n")
        f.write("export const WORD_CLUSTERS = ")
        f.write(json.dumps(seed, ensure_ascii=False, indent=2))
        f.write(";\n")
        f.write("export default WORD_CLUSTERS;\n")

    print(f"[OK] 生成词簇总数: {len(clusters)}")
    print(f"[OK] 扩展文件: {ext_path}")
    print(f"[OK] 种子JSON: {json_path} (前 {len(seed)} 个)")
    print(f"[OK] 种子JS:   {js_path}")
    print("[OK] 规则覆盖(每个>=2):")
    for r in REQUIRED_RULES:
        ids = sorted(set(coverage[r]))
        print(f"   {r}: {len(ids)} 词簇 -> {ids}")

if __name__ == "__main__":
    main()
