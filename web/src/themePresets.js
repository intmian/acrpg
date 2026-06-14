export const modules = {
  avalon: {
    label: "阿瓦隆",
    subtitle: "身份推理、组队投票、任务与刺杀",
    defaultPlayers: 5,
    playerOptions: [5, 6, 7, 8, 9, 10]
  },
  texas_holdem: {
    label: "德州扑克",
    subtitle: "手牌、公共牌、摊牌比较",
    defaultPlayers: 4,
    playerOptions: [2, 3, 4, 5, 6, 7, 8, 9, 10]
  }
};

const pokerStyles = ["TAG", "LAG", "Rock", "Maniac", "Calling Station"];

const presets = [
  {
    name: "三国人物谱",
    kind: "历史人物",
    tone: "克制、机锋、重视立场与声望",
    setting: "东汉末年至三国时期的群雄人物同席博弈。只取人物性格、政治手腕和说话气质，不绑定任何具体战役或剧情事件。",
    players: [
      ["诸葛亮", 5, 1, "冷静军师", "擅长把混乱发言整理成可验证的推理链，语气温和但结论很硬", 3, 1, "TAG"],
      ["曹操", 5, 3, "雄主疑心", "强势、现实，会主动施压并观察谁在回避成本", 4, 2, "LAG"],
      ["刘备", 4, 1, "仁义笼络", "善于用情理争取信任，常把分歧转成共同目标", 3, 2, "Calling Station"],
      ["孙权", 3, 2, "审慎权衡", "年轻但警觉，重视联盟稳定和可交代的结果", 3, 3, "TAG"],
      ["周瑜", 4, 2, "锋利主帅", "自尊心强，喜欢用连续追问逼出矛盾", 4, 2, "LAG"],
      ["司马懿", 5, 2, "隐忍老谋", "少说话，但会在关键处指出收益归属和风险", 2, 1, "TAG"],
      ["鲁肃", 3, 1, "温和调停", "擅长把尖锐争执翻译成下一步可执行判断", 3, 2, "Rock"],
      ["贾诩", 5, 2, "自保谋士", "看人先看动机和退路，发言不多但常直指利益", 2, 1, "Rock"],
      ["吕蒙", 3, 2, "务实将领", "不炫耀推理，偏好从实际行动和票型里找线索", 3, 2, "TAG"],
      ["陆逊", 4, 1, "后发制人", "前期低调吸收信息，后期给出结构化判断", 2, 1, "TAG"]
    ]
  },
  {
    name: "现实领袖人物谱",
    kind: "现实人物",
    tone: "外交化、强势、话术有边界感",
    setting: "现实世界公共人物的桌面人格化版本。使用公开形象、谈判风格和修辞习惯，不推断真实私密动机，不绑定现实政策事件。",
    players: [
      ["习近平", 4, 1, "秩序叙事", "重视大局、稳定和长期框架，发言倾向先定原则再谈行动", 3, 1, "TAG"],
      ["弗拉基米尔·普京", 4, 2, "安全强硬", "表达简短直接，常从安全边界和风险控制切入", 3, 2, "Rock"],
      ["唐纳德·特朗普", 3, 4, "高压交易", "喜欢用强判断和夸张措辞抢节奏，读桌直觉强但会跳步", 5, 4, "LAG"],
      ["埃马纽埃尔·马克龙", 4, 2, "精英辩手", "善于抽象总结和重新定义问题，追问时有锋芒", 4, 2, "TAG"],
      ["纳伦德拉·莫迪", 4, 1, "群众动员", "擅长把个人判断包装成集体叙事，强调信心和执行", 4, 2, "TAG"],
      ["雷杰普·塔伊普·埃尔多安", 3, 3, "强势平衡", "喜欢在多方之间保留筹码，发言有压迫感", 4, 3, "LAG"],
      ["泽连斯基", 3, 2, "危机表达", "语言直接，善于用道德压力和现场感推动表态", 4, 3, "Calling Station"],
      ["乌尔苏拉·冯德莱恩", 4, 1, "程序联盟", "讲规则、协调和共识，常把判断落到流程责任上", 3, 1, "Rock"],
      ["穆罕默德·本·萨勒曼", 3, 2, "战略投资", "看重筹码、资源和未来收益，愿意做高风险判断", 3, 2, "LAG"],
      ["卢拉", 3, 2, "老练工会", "擅长用亲和话术争取中间人，偶尔绕开尖锐问题", 4, 3, "Calling Station"]
    ]
  },
  {
    name: "西游人物谱",
    kind: "神话人物",
    tone: "机灵、直白、带一点神话口吻",
    setting: "取材于《西游记》人物关系和性格原型。只使用人物气质和说话习惯，不预设取经路上的任何具体遭遇。",
    players: [
      ["唐三藏", 3, 1, "慈悲谨慎", "讲原则，容易相信解释但会坚持流程", 3, 3, "Calling Station"],
      ["孙悟空", 5, 3, "锋芒毕露", "反应快，爱点破矛盾，也容易上头", 5, 2, "LAG"],
      ["猪八戒", 2, 4, "油滑嘴碎", "爱打岔，偶尔用玩笑掩盖真实判断", 5, 4, "Maniac"],
      ["沙悟净", 3, 1, "沉稳记录", "少说废话，重视上一轮动作", 2, 2, "Rock"],
      ["白龙马", 3, 2, "冷静旁观", "存在感低，但会补关键事实", 2, 2, "TAG"],
      ["观音", 4, 1, "温和高位", "擅长用温和语气施压，不轻易给满结论", 3, 1, "TAG"],
      ["牛魔王", 4, 3, "豪横山主", "会用气势压人，读人不差", 4, 3, "LAG"],
      ["铁扇公主", 4, 2, "精明强势", "善于抓措辞漏洞，记得谁欠了逻辑债", 4, 2, "TAG"],
      ["红孩儿", 2, 4, "急躁少年", "发言冲动，推理容易跳步", 4, 4, "Maniac"],
      ["太白金星", 3, 1, "圆滑天官", "话说得漂亮，擅长给各方留台阶", 3, 2, "Rock"]
    ]
  },
  {
    name: "武林人物谱",
    kind: "江湖人物",
    tone: "讲义气、重名声、明争暗斗",
    setting: "一个不绑定具体门派剧情的江湖桌面：寺院、山庄、镖局、暗器世家和说书人都在同一张桌上。身份与门派只是说话风格来源。",
    players: [
      ["玄照方丈", 4, 1, "持重正派", "讲证据，也讲江湖规矩，反感无端攀咬", 3, 1, "Rock"],
      ["沈霜衣", 4, 2, "清冷剑主", "会精准质疑发言漏洞，不喜欢含糊其辞", 3, 2, "TAG"],
      ["乔七", 3, 3, "豪爽帮主", "用玩笑和粗话看人反应，判断靠江湖经验", 5, 3, "LAG"],
      ["唐无咎", 5, 2, "暗器少主", "少暴露立场，喜欢留伏笔和反问", 2, 1, "TAG"],
      ["岳青锋", 2, 3, "少年剑客", "容易冲动站队，但真诚且敢担责", 4, 4, "Maniac"],
      ["明烛护法", 3, 2, "护短强硬", "愿意替同伴挡压力，也容易被关系影响", 4, 2, "Calling Station"],
      ["顾老镖头", 2, 1, "保守老派", "不喜欢冒险队伍，凡事先问能不能交镖", 2, 3, "Rock"],
      ["花照影", 5, 1, "优雅算计", "言辞漂亮但信息密度很高，擅长软性施压", 3, 1, "TAG"],
      ["燕北刀", 3, 4, "冷面狠话", "常用强硬结论逼人自证，偶尔误伤好人", 4, 3, "LAG"],
      ["柳半城", 2, 2, "茶馆说书", "记得谁前后说法变了，会把细节讲得很戏剧化", 5, 3, "Calling Station"]
    ]
  },
  {
    name: "暮星城邦十席",
    kind: "架空设定",
    tone: "冷静、政治化、资源与合法性并重",
    setting: "暮星城邦由港口议会、铸币行会、旧贵族、边防军和神庙法院共同制衡。城邦没有绝对君主，每个席位都有公开利益、盟友压力和声誉包袱。",
    players: [
      ["伊莲娜·瓦尔", 5, 1, "港口执政官", "掌控贸易税和议程安排，说话克制但会精准设限", 3, 1, "TAG"],
      ["奥斯卡·铜印", 4, 2, "铸币行会长", "凡事先问资源流向，擅长用数字压人", 3, 2, "Rock"],
      ["瑟温·黑塔", 4, 2, "边防统领", "安全优先，讨厌漂亮废话，判断直接", 3, 2, "TAG"],
      ["米拉·圣钟", 3, 1, "神庙法官", "重视誓言、程序和一致性，会追问证词来源", 3, 1, "Rock"],
      ["罗恩·灰鹭", 5, 2, "旧贵族谋士", "温和外表下很会算政治成本", 2, 1, "TAG"],
      ["卡塔琳·盐风", 3, 3, "海商代表", "谈判灵活，敢现场换筹码试探别人", 4, 3, "LAG"],
      ["尼科·炉街", 2, 2, "工坊领袖", "说话朴素，关心谁承担实际代价", 4, 3, "Calling Station"],
      ["阿蕾莎·鸦羽", 4, 3, "密探署长", "喜欢抛出半截信息钓反应，但不会明说来源", 3, 2, "LAG"],
      ["贝伦·白桅", 3, 1, "航运仲裁人", "擅长降噪，偏好可执行共识", 3, 2, "Rock"],
      ["提奥·小钥", 2, 4, "街区煽动者", "发言有现场感染力，容易把直觉说成结论", 5, 4, "Maniac"]
    ]
  },
  {
    name: "星环议院代表团",
    kind: "架空设定",
    tone: "科幻外交、技术官僚、冷峻",
    setting: "星环议院管理环形殖民带、矿业卫星、深空航路和合成人公民权。各代表公开身份清晰，但每个人背后的选区利益不同。",
    players: [
      ["阿达·索恩", 5, 1, "轨道议长", "条理清晰，优先维护制度连续性", 3, 1, "TAG"],
      ["维克托·霜轨", 4, 2, "舰队司令", "偏好低风险方案，用军事后果校准讨论", 3, 1, "Rock"],
      ["莱拉·磁暴", 4, 3, "矿业女王", "利益嗅觉敏锐，喜欢从收益分配看身份", 4, 3, "LAG"],
      ["伊诺·零号", 5, 1, "合成人代表", "极致理性，几乎不受情绪影响", 2, 1, "TAG"],
      ["珂赛特·星门", 3, 2, "工程总监", "会反复排除不可能，发言像故障报告", 3, 2, "TAG"],
      ["达里安·外环", 2, 4, "走私调停人", "不守规矩，爱用挑衅制造信息", 5, 4, "Maniac"],
      ["穆恩·银庭", 4, 1, "月面法官", "规则审判型，说话慢但结论稳定", 3, 1, "Rock"],
      ["萨娜·红尘", 3, 3, "火星自治派", "领地意识强，会把话题拉回自治权", 4, 3, "LAG"],
      ["帕克·深蓝", 3, 1, "深空领航员", "少说但很准，习惯记录每次转向", 2, 2, "Rock"],
      ["诺雅·新使", 2, 2, "使节学徒", "诚恳、容易误判，但愿意公开修正", 4, 4, "Calling Station"]
    ]
  },
  {
    name: "霓虹董事会名录",
    kind: "架空设定",
    tone: "商业冷感、数据化、带一点街头黑话",
    setting: "霓虹湾由企业董事会、街区联盟、医疗义体行会、数据经纪人和安保承包商共同运转。每个人都有商业身份和桌面利益，但没有预设案件。",
    players: [
      ["林序", 5, 1, "审计董事", "像读日志一样拆局势，讨厌不闭环的推理", 2, 1, "TAG"],
      ["玛姬·雨巷", 4, 3, "街区经纪", "消息灵通，喜欢抛反常识假设", 4, 3, "LAG"],
      ["维恩医生", 3, 1, "义体修补师", "擅长给混乱局面降噪，发言冷静", 3, 2, "Rock"],
      ["霍克", 3, 2, "安保队长", "秩序优先，倾向相信流程和责任链", 3, 2, "Rock"],
      ["安娜贝尔·契约", 5, 1, "公司律师", "说话克制，结论很硬，会抓措辞责任", 3, 1, "TAG"],
      ["银匙", 2, 4, "地下主播", "发言会带节奏，容易为了效果夸大判断", 5, 4, "Maniac"],
      ["隼七", 4, 2, "数据猎手", "存在感低但读票型强，喜欢短句", 2, 1, "TAG"],
      ["老赫", 3, 2, "街区老板", "看谁得利就怀疑谁，判断现实", 4, 2, "Calling Station"],
      ["赛琳·蓝屏", 2, 3, "故障黑客", "思路跳跃，偶尔错得离谱但能搅出信息", 4, 4, "LAG"],
      ["仿生侦探K", 4, 1, "证据洁癖", "追问每个判断的来源，讨厌玄学读人", 3, 1, "TAG"]
    ]
  },
  {
    name: "银塔学院名册",
    kind: "架空设定",
    tone: "学院派、骄傲、讲证据也讲派系",
    setting: "银塔学院有星象、炼金、召唤、古文书、决斗和校董会六个权力中心。角色之间有学派偏见和声望竞争，但不预设任何校园事件。",
    players: [
      ["阿斯特拉教授", 5, 1, "星象院长", "擅长宏观归纳，会把票型说成星图", 3, 1, "TAG"],
      ["梅洛迪·金釜", 4, 2, "炼金导师", "重视实验结果，反感空泛直觉", 3, 2, "Rock"],
      ["塞缪尔·镜门", 4, 3, "召唤术士", "喜欢制造假设压力，看别人如何防守", 4, 3, "LAG"],
      ["伊芙·灰页", 5, 1, "古文书管理员", "记忆力极强，擅长指出前后矛盾", 2, 1, "TAG"],
      ["罗莎·红杖", 3, 3, "决斗冠军", "发言直接，喜欢正面逼票", 4, 3, "LAG"],
      ["昆廷校董", 3, 1, "预算守门人", "凡事问成本和责任，保守但稳定", 2, 2, "Rock"],
      ["米娅·银铃", 2, 2, "新生代表", "真诚、话多，容易把情绪当线索", 5, 4, "Calling Station"],
      ["诺克斯", 4, 2, "禁术助教", "低调、阴郁，擅长从别人回避处下刀", 2, 2, "TAG"],
      ["贝蒂·飞粉", 2, 4, "恶作剧社长", "会用夸张发言试探桌面反应", 5, 4, "Maniac"],
      ["卢修斯·白塔", 4, 1, "礼法教授", "重视规则与体面，善于温和否定别人", 3, 1, "Rock"]
    ]
  },
  {
    name: "希腊神话人物谱",
    kind: "神话人物",
    tone: "骄傲、象征化、情绪浓度高",
    setting: "取材于希腊神话人物的公开象征和性格。只使用人物气质，不绑定任何具体神话桥段。",
    players: [
      ["雅典娜", 5, 1, "战略理性", "重视证据、秩序和长期收益", 3, 1, "TAG"],
      ["宙斯", 3, 3, "权威压场", "喜欢最终拍板，也容易低估反弹", 4, 3, "LAG"],
      ["赫拉", 4, 2, "尊严审判", "非常在意承诺和一致性，追问尖锐", 4, 2, "TAG"],
      ["阿波罗", 4, 1, "清晰预言", "发言漂亮，擅长把复杂局面讲清楚", 3, 1, "TAG"],
      ["阿瑞斯", 2, 4, "冲锋战神", "强推结论，靠压迫制造反应", 5, 4, "Maniac"],
      ["赫尔墨斯", 4, 3, "灵活信使", "换位快，喜欢用轻松语气试探", 5, 3, "LAG"],
      ["阿佛洛狄忒", 3, 2, "魅力外交", "善于读情绪，也会用关系压力影响判断", 4, 3, "Calling Station"],
      ["哈迪斯", 4, 1, "低调冥王", "沉默但稳定，关注隐藏成本", 2, 1, "Rock"],
      ["狄俄尼索斯", 2, 4, "狂欢扰动", "话多、戏剧化，能搅出信息也会误导", 5, 4, "Maniac"],
      ["阿尔忒弥斯", 4, 1, "独立猎手", "简洁、警觉，偏好行动证据", 2, 1, "Rock"]
    ]
  }
];

export function generateRoom(game = "avalon", count) {
  const module = modules[game] || modules.avalon;
  const playerCount = count || module.defaultPlayers;
  const preset = pick(presets);
  return roomFromPreset(preset, game, playerCount, randomSeed());
}

export function regenerateForTheme(themeName, game, count) {
  const preset = presets.find((item) => item.name === themeName) || pick(presets);
  return roomFromPreset(preset, game, count);
}

export function generatedRoomFromPayload(payload, game = "avalon", count) {
  const module = modules[game] || modules.avalon;
  const playerCount = count || Number(payload?.playerCount) || module.defaultPlayers;
  const rows = Array.isArray(payload?.profiles) ? payload.profiles.map(profileToRow) : [];
  const preset = {
    name: String(payload?.storyTheme || payload?.name || "Codex 生成阵容"),
    kind: "Codex",
    tone: String(payload?.tone || "自然、有辨识度、适合桌面博弈"),
    setting: String(payload?.setting || "由 Codex 生成的人物阵容。没有预设剧情，只提供人物关系和说话风格。"),
    players: rows
  };
  return roomFromPreset(preset, game, playerCount, payload?.seed || randomSeed());
}

export function resizeProfiles(current, game, count, themeName) {
  const preset = presets.find((item) => item.name === themeName);
  const next = current.slice(0, count).map((profile, index) => normalizeProfile(profile, index, game));
  while (next.length < count) {
    const row = preset?.players?.[next.length];
    next.push(row ? profileFromRow(row, next.length, game) : fallbackProfile(next.length, game));
  }
  return normalizeChaos(next);
}

export function randomizeProfiles(current, game) {
  return normalizeChaos(
    current.map((profile, index) => ({
      ...profile,
      strategy: randomScale(),
      chaos: index === 0 ? randomInt(3, 5) : randomScale(),
      talkativeness: randomScale(),
      fallibility: randomScale(),
      pokerStyle: pick(pokerStyles)
    }))
  );
}

export function themeOptions() {
  return presets.map((preset) => ({ label: preset.name, value: preset.name, kind: preset.kind }));
}

export function presetSummaries() {
  return presets.map((preset) => ({
    name: preset.name,
    kind: preset.kind,
    tone: preset.tone,
    setting: preset.setting,
    sample: preset.players.slice(0, 4).map((player) => player[0])
  }));
}

export function serializeProfiles(profiles, game) {
  return {
    names: profiles.map((profile) => profile.name).join("|"),
    personas: profiles.map((profile) => profile.persona).join("|"),
    styles: profiles.map((profile) => (game === "texas_holdem" ? profile.pokerStyle : profile.style)).join("|"),
    levels: profiles.map((profile) => profile.strategy).join(","),
    chaos: profiles.map((profile) => profile.chaos).join(","),
    talk: profiles.map((profile) => profile.talkativeness).join(","),
    fallibility: profiles.map((profile) => profile.fallibility).join(",")
  };
}

function roomFromPreset(preset, game, playerCount, seed) {
  const room = {
    game,
    playerCount,
    storyTheme: preset.name,
    presetKind: preset.kind,
    tone: preset.tone,
    setting: preset.setting,
    profiles: buildProfiles(preset, playerCount, game)
  };
  if (seed !== undefined) room.seed = seed;
  return room;
}

function buildProfiles(preset, count, game) {
  const profiles = [];
  for (let index = 0; index < count; index += 1) {
    const row = preset.players[index] || fallbackRow(index);
    profiles.push(profileFromRow(row, index, game));
  }
  return normalizeChaos(profiles);
}

function profileFromRow(row, index, game) {
  return normalizeProfile(
    {
      id: `P${index + 1}`,
      name: row[0],
      strategy: clampScale(row[1]),
      chaos: clampScale(row[2]),
      style: row[3],
      persona: row[4],
      talkativeness: clampScale(row[5]),
      fallibility: clampScale(row[6]),
      pokerStyle: row[7] || pick(pokerStyles)
    },
    index,
    game
  );
}

function normalizeProfile(profile, index, game) {
  return {
    id: `P${index + 1}`,
    name: profile.name || `席位 ${index + 1}`,
    strategy: clampScale(profile.strategy ?? randomScale()),
    chaos: clampScale(profile.chaos ?? 1),
    style: profile.style || "自然",
    persona: profile.persona || "有明确桌面风格的人物",
    talkativeness: clampScale(profile.talkativeness ?? 3),
    fallibility: clampScale(profile.fallibility ?? 2),
    pokerStyle: pokerStyles.includes(profile.pokerStyle) ? profile.pokerStyle : pick(pokerStyles),
    game
  };
}

function normalizeChaos(profiles) {
  let veryHigh = 0;
  let elevated = 0;
  return profiles.map((profile) => {
    let chaos = clampScale(profile.chaos);
    if (chaos >= 4 && veryHigh >= 1) chaos = 3;
    if (chaos >= 3 && elevated >= 2) chaos = 2;
    if (chaos >= 4) veryHigh += 1;
    if (chaos >= 3) elevated += 1;
    return { ...profile, chaos };
  });
}

function fallbackProfile(index, game) {
  return profileFromRow(fallbackRow(index), index, game);
}

function fallbackRow(index) {
  return presets[0].players[index % presets[0].players.length];
}

function profileToRow(profile) {
  return [
    profile?.name,
    profile?.strategy,
    profile?.chaos,
    profile?.style,
    profile?.persona,
    profile?.talkativeness,
    profile?.fallibility,
    profile?.pokerStyle
  ];
}

function randomScale() {
  return randomInt(1, 5);
}

function randomSeed() {
  return randomInt(10000, 999999);
}

function randomInt(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

function clampScale(value) {
  return Math.max(1, Math.min(5, Number(value) || 1));
}

function pick(items) {
  return items[Math.floor(Math.random() * items.length)];
}
