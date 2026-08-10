// BestBay 词簇种子（前 19 个，JS 导出，兼容 Node/前端）
export const WORD_CLUSTERS = [
  {
    "cluster_id": "c0001",
    "core_word": "affect",
    "ph": "/əˈfekt/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 3,
    "favorite_meaning": "v. 影响",
    "family_nodes": [
      {
        "word": "effect",
        "pos": "n.",
        "meaning": "影响；效果"
      },
      {
        "word": "affective",
        "pos": "adj.",
        "meaning": "情感的"
      }
    ],
    "exam_sentences": [
      {
        "stem": "The rain may _____ his mood.",
        "hint": "（D001）形副混淆·注意词性填动词",
        "answer": "affect"
      },
      {
        "stem": "Climate change _____ agriculture deeply.",
        "hint": "（C001）affect/effect 混淆·此处需动词",
        "answer": "affect"
      }
    ],
    "writing_collocation": "have an effect on",
    "confusion_pairs": [
      {
        "a": "affect",
        "b": "effect",
        "tip": "v. affect / n. effect"
      }
    ],
    "recall_clue": "a 开头多为动词，e 开头多为名词"
  },
  {
    "cluster_id": "c0002",
    "core_word": "attend",
    "ph": "/əˈtend/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 2,
    "favorite_meaning": "v. 参加；照料",
    "family_nodes": [
      {
        "word": "attention",
        "pos": "n.",
        "meaning": "注意"
      },
      {
        "word": "attentive",
        "pos": "adj.",
        "meaning": "专心的"
      }
    ],
    "exam_sentences": [
      {
        "stem": "He didn't _____ the meeting yesterday.",
        "hint": "（D003）时态·yesterday 用过去时（P001）犹豫>4秒将标记",
        "answer": "attend"
      }
    ],
    "writing_collocation": "pay attention to",
    "confusion_pairs": [
      {
        "a": "attend",
        "b": "intend",
        "tip": "拼写易混：attend/intend"
      }
    ],
    "recall_clue": "双写 t：at-tend"
  },
  {
    "cluster_id": "c0003",
    "core_word": "achieve",
    "ph": "/əˈtʃiːv/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 3,
    "favorite_meaning": "v. 实现；达到",
    "family_nodes": [
      {
        "word": "achievement",
        "pos": "n.",
        "meaning": "成就"
      },
      {
        "word": "achievable",
        "pos": "adj.",
        "meaning": "可实现的"
      }
    ],
    "exam_sentences": [
      {
        "stem": "They finally _____ their dream.",
        "hint": "（D005）非谓语·此处作谓语用原形",
        "answer": "achieve"
      }
    ],
    "writing_collocation": "achieve one's goal",
    "confusion_pairs": [
      {
        "a": "achieve",
        "b": "believe",
        "tip": "拼写易混：ie 组合"
      }
    ],
    "recall_clue": "ch 发音 /tʃ/"
  },
  {
    "cluster_id": "c0004",
    "core_word": "accept",
    "ph": "/əkˈsept/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 2,
    "favorite_meaning": "v. 接受",
    "family_nodes": [
      {
        "word": "acceptable",
        "pos": "adj.",
        "meaning": "可接受的"
      },
      {
        "word": "acceptance",
        "pos": "n.",
        "meaning": "接受；认可"
      }
    ],
    "exam_sentences": [
      {
        "stem": "She _____ the invitation gladly.",
        "hint": "（D002）冠词·invitation 前用 the/an",
        "answer": "accept"
      }
    ],
    "writing_collocation": "accept an invitation",
    "confusion_pairs": [
      {
        "a": "accept",
        "b": "except",
        "tip": "accept 接受 / except 除…外"
      }
    ],
    "recall_clue": "ac- 表“向”"
  },
  {
    "cluster_id": "c0005",
    "core_word": "advise",
    "ph": "/ədˈvaɪz/",
    "level": "必修一",
    "exam_frequency": "B",
    "difficulty": 3,
    "favorite_meaning": "v. 建议",
    "family_nodes": [
      {
        "word": "advice",
        "pos": "n.",
        "meaning": "建议"
      },
      {
        "word": "advisable",
        "pos": "adj.",
        "meaning": "明智的"
      }
    ],
    "exam_sentences": [
      {
        "stem": "I _____ you to study harder.",
        "hint": "（C002）adapt/adopt 混淆·此处是建议（P002）连错2次进急救包",
        "answer": "advise"
      },
      {
        "stem": "Could you give me some _____?",
        "hint": "（C002）advice 为不可数名词",
        "answer": "advice"
      }
    ],
    "writing_collocation": "advise sb to do",
    "confusion_pairs": [
      {
        "a": "advise",
        "b": "advice",
        "tip": "v. advise / n. advice（c 发 /s/）"
      }
    ],
    "recall_clue": "s 与 c 发音不同"
  },
  {
    "cluster_id": "c0006",
    "core_word": "allow",
    "ph": "/əˈlaʊ/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 2,
    "favorite_meaning": "v. 允许",
    "family_nodes": [
      {
        "word": "allowance",
        "pos": "n.",
        "meaning": "津贴"
      },
      {
        "word": "disallow",
        "pos": "v.",
        "meaning": "禁止"
      }
    ],
    "exam_sentences": [
      {
        "stem": "My parents don't _____ me to stay up late.",
        "hint": "（D005）非谓语·allow sb to do",
        "answer": "allow"
      }
    ],
    "writing_collocation": "allow sb to do",
    "confusion_pairs": [
      {
        "a": "allow",
        "b": "aloud",
        "tip": "allow 允许 / aloud 大声地"
      }
    ],
    "recall_clue": "双写 l：al-low"
  },
  {
    "cluster_id": "c0007",
    "core_word": "appear",
    "ph": "/əˈpɪə(r)/",
    "level": "必修一",
    "exam_frequency": "B",
    "difficulty": 3,
    "favorite_meaning": "v. 出现；显得",
    "family_nodes": [
      {
        "word": "appearance",
        "pos": "n.",
        "meaning": "出现；外貌"
      },
      {
        "word": "disappear",
        "pos": "v.",
        "meaning": "消失"
      }
    ],
    "exam_sentences": [
      {
        "stem": "A rainbow _____ after the rain.",
        "hint": "（D003）时态·过去时",
        "answer": "appeared"
      }
    ],
    "writing_collocation": "make an appearance",
    "confusion_pairs": [
      {
        "a": "appear",
        "b": "disappear",
        "tip": "反义：dis- 前缀"
      }
    ],
    "recall_clue": "dis- 表否定"
  },
  {
    "cluster_id": "c0008",
    "core_word": "argue",
    "ph": "/ˈɑːɡjuː/",
    "level": "必修一",
    "exam_frequency": "B",
    "difficulty": 3,
    "favorite_meaning": "v. 争论；主张",
    "family_nodes": [
      {
        "word": "argument",
        "pos": "n.",
        "meaning": "争论；论点"
      },
      {
        "word": "arguable",
        "pos": "adj.",
        "meaning": "可论证的"
      }
    ],
    "exam_sentences": [
      {
        "stem": "They _____ about the plan for an hour.",
        "hint": "（D003）时态·for an hour 用现在完成",
        "answer": "have argued"
      }
    ],
    "writing_collocation": "argue with sb",
    "confusion_pairs": [
      {
        "a": "argue",
        "b": "anger",
        "tip": "拼写易混：gue/ger"
      }
    ],
    "recall_clue": "ue 结尾"
  },
  {
    "cluster_id": "c0009",
    "core_word": "avoid",
    "ph": "/əˈvɔɪd/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 3,
    "favorite_meaning": "v. 避免",
    "family_nodes": [
      {
        "word": "avoidance",
        "pos": "n.",
        "meaning": "回避"
      },
      {
        "word": "avoidable",
        "pos": "adj.",
        "meaning": "可避免的"
      }
    ],
    "exam_sentences": [
      {
        "stem": "You should _____ making the same mistake.",
        "hint": "（D005）非谓语·avoid doing（P001）犹豫>4秒将标记",
        "answer": "avoid"
      }
    ],
    "writing_collocation": "avoid doing sth",
    "confusion_pairs": [
      {
        "a": "avoid",
        "b": "aside",
        "tip": "拼写易混"
      }
    ],
    "recall_clue": "oi 发 /ɔɪ/"
  },
  {
    "cluster_id": "c0010",
    "core_word": "believe",
    "ph": "/bɪˈliːv/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 2,
    "favorite_meaning": "v. 相信",
    "family_nodes": [
      {
        "word": "belief",
        "pos": "n.",
        "meaning": "信念"
      },
      {
        "word": "unbelievable",
        "pos": "adj.",
        "meaning": "难以置信的"
      }
    ],
    "exam_sentences": [
      {
        "stem": "I _____ what he said.",
        "hint": "（D002）冠词·what 引导从句无需冠词",
        "answer": "believe"
      }
    ],
    "writing_collocation": "believe in",
    "confusion_pairs": [
      {
        "a": "believe",
        "b": "relieve",
        "tip": "拼写易混：lie 组合"
      }
    ],
    "recall_clue": "f 变 v：be-lief"
  },
  {
    "cluster_id": "c0011",
    "core_word": "real",
    "ph": "/ˈrɪəl/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 2,
    "favorite_meaning": "adj. 真实的",
    "family_nodes": [
      {
        "word": "really",
        "pos": "adv.",
        "meaning": "真正地"
      },
      {
        "word": "realize",
        "pos": "v.",
        "meaning": "意识到"
      }
    ],
    "exam_sentences": [
      {
        "stem": "Is this a _____ story?",
        "hint": "（D001）形副混淆·修饰名词用形容词",
        "answer": "real"
      }
    ],
    "writing_collocation": "real life",
    "confusion_pairs": [
      {
        "a": "real",
        "b": "really",
        "tip": "adj. real / adv. really"
      }
    ],
    "recall_clue": "形容词修饰名词"
  },
  {
    "cluster_id": "c0012",
    "core_word": "quick",
    "ph": "/kwɪk/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 2,
    "favorite_meaning": "adj. 快的",
    "family_nodes": [
      {
        "word": "quickly",
        "pos": "adv.",
        "meaning": "快速地"
      },
      {
        "word": "quicken",
        "pos": "v.",
        "meaning": "加快"
      }
    ],
    "exam_sentences": [
      {
        "stem": "He ran _____ to catch the bus.",
        "hint": "（D001）形副混淆·修饰动词用副词",
        "answer": "quickly"
      }
    ],
    "writing_collocation": "a quick reply",
    "confusion_pairs": [
      {
        "a": "quick",
        "b": "quiet",
        "tip": "quick 快 / quiet 安静"
      }
    ],
    "recall_clue": "副词加 -ly"
  },
  {
    "cluster_id": "c0013",
    "core_word": "careful",
    "ph": "/ˈkeəfl/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 3,
    "favorite_meaning": "adj. 小心的",
    "family_nodes": [
      {
        "word": "carefully",
        "pos": "adv.",
        "meaning": "小心地"
      },
      {
        "word": "careless",
        "pos": "adj.",
        "meaning": "粗心的"
      }
    ],
    "exam_sentences": [
      {
        "stem": "Listen _____ to the teacher.",
        "hint": "（D001）形副混淆·修饰动词用副词",
        "answer": "carefully"
      }
    ],
    "writing_collocation": "be careful with",
    "confusion_pairs": [
      {
        "a": "careful",
        "b": "careless",
        "tip": "反义：-less 否定"
      }
    ],
    "recall_clue": "-less 表否定"
  },
  {
    "cluster_id": "c0014",
    "core_word": "easy",
    "ph": "/ˈiːzi/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 2,
    "favorite_meaning": "adj. 容易的",
    "family_nodes": [
      {
        "word": "easily",
        "pos": "adv.",
        "meaning": "容易地"
      },
      {
        "word": "ease",
        "pos": "n.",
        "meaning": "轻松"
      }
    ],
    "exam_sentences": [
      {
        "stem": "The problem can be solved _____.",
        "hint": "（D001）形副混淆·修饰动词用副词",
        "answer": "easily"
      }
    ],
    "writing_collocation": "take it easy",
    "confusion_pairs": [
      {
        "a": "easy",
        "b": "easily",
        "tip": "辅音+y 变 ily"
      }
    ],
    "recall_clue": "y→ily 变副词"
  },
  {
    "cluster_id": "c0015",
    "core_word": "slow",
    "ph": "/sləʊ/",
    "level": "必修一",
    "exam_frequency": "B",
    "difficulty": 2,
    "favorite_meaning": "adj. 慢的",
    "family_nodes": [
      {
        "word": "slowly",
        "pos": "adv.",
        "meaning": "缓慢地"
      },
      {
        "word": "slowness",
        "pos": "n.",
        "meaning": "缓慢"
      }
    ],
    "exam_sentences": [
      {
        "stem": "The tortoise moved _____ forward.",
        "hint": "（D001）形副混淆·修饰动词用副词",
        "answer": "slowly"
      }
    ],
    "writing_collocation": "slow down",
    "confusion_pairs": [
      {
        "a": "slow",
        "b": "slowly",
        "tip": "形/副成对"
      }
    ],
    "recall_clue": "直接加 -ly"
  },
  {
    "cluster_id": "c0016",
    "core_word": "happy",
    "ph": "/ˈhæpi/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 2,
    "favorite_meaning": "adj. 快乐的",
    "family_nodes": [
      {
        "word": "happily",
        "pos": "adv.",
        "meaning": "快乐地"
      },
      {
        "word": "happiness",
        "pos": "n.",
        "meaning": "幸福"
      }
    ],
    "exam_sentences": [
      {
        "stem": "The children played _____ in the park.",
        "hint": "（D001）形副混淆·修饰动词用副词",
        "answer": "happily"
      }
    ],
    "writing_collocation": "make sb happy",
    "confusion_pairs": [
      {
        "a": "happy",
        "b": "happiness",
        "tip": "y→iness 变名词"
      }
    ],
    "recall_clue": "y→ily 变副词"
  },
  {
    "cluster_id": "c0017",
    "core_word": "serious",
    "ph": "/ˈsɪəriəs/",
    "level": "必修一",
    "exam_frequency": "B",
    "difficulty": 3,
    "favorite_meaning": "adj. 严肃的；严重的",
    "family_nodes": [
      {
        "word": "seriously",
        "pos": "adv.",
        "meaning": "严肃地；严重地"
      },
      {
        "word": "seriousness",
        "pos": "n.",
        "meaning": "严重性"
      }
    ],
    "exam_sentences": [
      {
        "stem": "He was _____ injured in the accident.",
        "hint": "（D001）形副混淆·修饰过去分词用副词",
        "answer": "seriously"
      }
    ],
    "writing_collocation": "take sth seriously",
    "confusion_pairs": [
      {
        "a": "serious",
        "b": "series",
        "tip": "拼写易混"
      }
    ],
    "recall_clue": "ous 形容词后缀"
  },
  {
    "cluster_id": "c0018",
    "core_word": "clear",
    "ph": "/klɪə(r)/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 2,
    "favorite_meaning": "adj. 清晰的",
    "family_nodes": [
      {
        "word": "clearly",
        "pos": "adv.",
        "meaning": "清晰地"
      },
      {
        "word": "clarify",
        "pos": "v.",
        "meaning": "澄清"
      }
    ],
    "exam_sentences": [
      {
        "stem": "Please speak _____ so we can hear you.",
        "hint": "（D001）形副混淆·修饰动词用副词",
        "answer": "clearly"
      }
    ],
    "writing_collocation": "make it clear",
    "confusion_pairs": [
      {
        "a": "clear",
        "b": "clean",
        "tip": "clear 清晰 / clean 干净"
      }
    ],
    "recall_clue": "ear 组合"
  },
  {
    "cluster_id": "c0019",
    "core_word": "good",
    "ph": "/ɡʊd/",
    "level": "必修一",
    "exam_frequency": "A",
    "difficulty": 1,
    "favorite_meaning": "adj. 好的",
    "family_nodes": [
      {
        "word": "well",
        "pos": "adv.",
        "meaning": "好地"
      },
      {
        "word": "goodness",
        "pos": "n.",
        "meaning": "美德"
      }
    ],
    "exam_sentences": [
      {
        "stem": "She sings _____.",
        "hint": "（D001）形副混淆·修饰动词用副词 well",
        "answer": "well"
      }
    ],
    "writing_collocation": "be good at",
    "confusion_pairs": [
      {
        "a": "good",
        "b": "well",
        "tip": "形 good / 副 well（不规则）"
      }
    ],
    "recall_clue": "不规则副词 well"
  }
];
export default WORD_CLUSTERS;
