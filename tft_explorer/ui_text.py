"""Short player-facing labels in Chinese and English."""

TEXT={
 'rank':('排行榜','Rankings'),'builds':('棋子出装推荐','Champion builds'),
 'navigate':('功能','Explore'),'import':('导入数据','Import data'),
 'folder':('数据文件夹','Data folder'),'loading':('正在加载…','Loading…'),
 'missing':('请先导入完整的数据包。','Import the complete data package first.'),
 'invalid':('数据文件无法读取，请重新导入。','Unable to read the dataset. Import it again.'),
 'champion':('棋子','Champions'),'trait':('普通羁绊','Regular traits'),
 'ordinary':('普通装备','Standard items'),'artifact':('奥恩神器','Artifacts'),
 'dimension':('查看分类','Category'),'sort':('排序','Sort by'),
 'top4_rate':('前四率从高到低','Top-four rate, highest first'),
 'average_placement':('平均名次从低到高','Average placement, lowest first'),
 'rate_difference':('前四率变化从高到低','Top-four change, highest first'),
 'sample_count':('样本量从高到低','Sample count, highest first'),
 'minimum':('最低样本量','Minimum samples'),'search':('搜索','Search'),
 'position':('排名','Rank'),'feature':('名称','Name'),'sample_n':('样本量','Samples'),
 'top4':('前四率','Top-four rate'),'average':('平均名次','Average placement'),
 'no_rows':('没有符合条件的结果。','No matching results.'),
 'choose_champion':('选择棋子','Choose a champion'),
 'champion_placeholder':('搜索或选择棋子','Search or choose a champion'),
 'equipped':('已装备的一件普通装备（可选）','One equipped standard item (optional)'),
 'none':('未选择','None'),
 'recommended':('推荐出装','Recommended items'),'paired':('推荐搭配','Recommended pairings'),
 'insufficient':('数据不足，暂无推荐。','Not enough data for recommendations.'),
 'pair_insufficient':('该搭配数据不足。','Not enough data for this pairing.'),
 'both_insufficient':('该搭配和单件参考数据均不足。','Not enough data for this pairing or a single-item reference.'),
 'single_reference':('单件参考','Single-item reference'),
 'baseline_rate':('对比前四率','Reference top-four rate'),
 'rate_change':('前四率变化（百分点）','Top-four change (pp)'),
 'show_small':('显示小样本（5–9条）','Include small samples (5–9)'),
 'sample_status':('样本','Sample'), 'small_sample':('小样本','Small sample'),
 'group_insufficient':('该分类数据不足。','Not enough data in this category.'),
 'intro_game':('云顶之弈是一款英雄联盟旗下的多人实时自走棋。8位玩家在对局中选择棋子，搭配羁绊、合成装备，争夺更高的名次。',
  'Teamfight Tactics is an eight-player auto battler set in the League of Legends universe. Players build teams, combine traits and craft items to compete for a higher finish.'),
 'intro_rules':('前四率是进入前四名的对局比例。羁绊为拥有相同特征的棋子提供加成，装备则增强棋子的战斗能力。',
  'Top-four rate is the share of games finished in the top four. Traits provide bonuses to matching champions, while items strengthen individual champions.'),
 'intro_purpose':('本项目帮助玩家快速查看棋子和装备的强势选择，并自定义查找出装组合的排名表现。',
  'Find strong champion and item choices, then explore how equipment combinations perform on a champion.'),
}


def translate(language,key):
    return TEXT[key][0 if language=='zh' else 1]
