// 덱 다국어 표시명 및 검색 별칭 사전 (데스크톱 `src/mdlogger/data/deck_translations.json`과 동일).
// 저장값(`my_deck`, `opp_deck`)은 항상 정본 한국어 덱 키를 유지하며, 화면 표시와 검색에만 사용한다.

import { bundledThemes, parseDeck, type ThemeKeys } from "../decks/deckSelection";
import { parseUiLanguage, type UiLanguage } from "../settings/webSettings";

export interface DeckTranslationEntry {
    readonly en: string;
    readonly ja: string;
    readonly aliases: readonly string[];
}

export const DECK_TRANSLATIONS: Readonly<Record<string, DeckTranslationEntry>> =
    {
        "K9": { en: "K9", ja: "K9", aliases: ["케이나인", "ケーナイン"] },
        "VS": { en: "Vanquish Soul", ja: "ヴァンキッシュ・ソウル", aliases: ["뱅키시 소울", "VS"] },
        "데먼스미스": { en: "Fiendsmith", ja: "デモンスミス", aliases: ["데먼", "데스스미스"] },
        "마기스토스": { en: "Magistus", ja: "マギストス", aliases: ["마기"] },
        "마술사": { en: "Pendulum Magician", ja: "魔術師", aliases: ["펜듈럼 마술사"] },
        "머메일": { en: "Mermail", ja: "水精鱗", aliases: ["マーメイル"] },
        "백룡": { en: "Blue-Eyes", ja: "青眼", aliases: ["푸른 눈", "Blue Eyes", "ブルーアイズ"] },
        "비틀트루퍼": { en: "Beetrooper", ja: "ビートルーパー", aliases: ["비틀"] },
        "비포스": { en: "Battlewasp", ja: "B・F", aliases: ["비 포스", "ビー・フォース"] },
        "십이수": { en: "Zoodiac", ja: "十二獣", aliases: ["십이"] },
        "아다마시아": { en: "Adamancipator", ja: "アダマシア", aliases: ["아다마"] },
        "아마조네스": { en: "Amazoness", ja: "アマゾネス", aliases: [] },
        "언체인드": { en: "Unchained", ja: "破械", aliases: ["언체", "파계"] },
        "원석": { en: "Primite", ja: "原石", aliases: ["프리마이트"] },
        "젬나이트": { en: "Gem-Knight", ja: "ジェムナイト", aliases: ["Gem Knight"] },
        "천년": { en: "Millennium", ja: "千年", aliases: ["천년의"] },
        "트라이브리게이드": { en: "Tri-Brigade", ja: "鉄獣戦線", aliases: ["트라게", "トライブリゲード"] },
        "해피": { en: "Harpie", ja: "ハーピィ", aliases: ["하피"] },
        "해황": { en: "Atlantean", ja: "海皇", aliases: [] },
        "황금궤": { en: "Shining Sarcophagus", ja: "光の黄金櫃", aliases: ["빛의 황금궤"] },
        K9VS: {
            en: "K9 Vanquish Soul",
            ja: "K9VS",
            aliases: ["K9 VS", "Vanquish Soul K9", "K9ヴァンキッシュ・ソウル"],
        },
        낙인: {
            en: "Branded",
            ja: "烙印",
            aliases: ["Branded Despia", "알버스", "데스피아", "烙印デスピア"],
        },
        낙인드테: {
            en: "Branded Dracotail",
            ja: "烙印ドラゴンテイル",
            aliases: ["낙인 드래곤테일", "Branded Dragontail", "Branded Dragon Tail", "烙印星辰", "烙印ドラテ"],
        },
        노르딕: {
            en: "Nordic",
            ja: "極星",
            aliases: ["Aesir", "극성", "극신", "極神"],
        },
        데먼야미: {
            en: "Fiendsmith Yummy",
            ja: "デモンスミスヤミー",
            aliases: ["데먼스미스 야미", "Fiendsmith Yammy"],
        },
        도그마티카: {
            en: "Dogmatika",
            ja: "ドラグマ",
            aliases: ["드래그마", "교단"],
        },
        드래곤테일: {
            en: "Dracotail",
            ja: "ドラゴンテイル",
            aliases: ["Dragontail", "Dragon Tail", "드테", "星辰", "ドラテ"],
        },
        라뷰린스: {
            en: "Labrynth",
            ja: "ラビュリンス",
            aliases: ["백은성", "라뷰"],
        },
        라이제올: {
            en: "Ryzeal",
            ja: "ライゼオル",
            aliases: ["제올"],
        },
        리시드: {
            en: "Odion",
            ja: "リシド",
            aliases: ["아누비스", "왕가의 신전", "Temple of the Kings"],
        },
        "마그넷 워리어": {
            en: "Magnet Warrior",
            ja: "磁石の戦士",
            aliases: ["자석의 전사", "마그넷"],
        },
        맬리스: {
            en: "Maliss",
            ja: "M∀LICE",
            aliases: ["M∀LICE", "멜리스", "말리스", "マリス"],
        },
        메멘토: {
            en: "Memento",
            ja: "メメント",
            aliases: ["명해합룡"],
        },
        문라이트: {
            en: "Lunalight",
            ja: "月光",
            aliases: ["루나라이트", "월광"],
        },
        미츠루기: {
            en: "Mitsurugi",
            ja: "巳剣",
            aliases: ["미검"],
        },
        미츠제올: {
            en: "Mitsurugi Ryzeal",
            ja: "巳剣ライゼオル",
            aliases: ["미츠루기 라이제올", "Ryzeal Mitsurugi"],
        },
        샐러맨그레이트: {
            en: "Salamangreat",
            ja: "転生炎獣",
            aliases: ["샐러맨", "전생염수"],
        },
        섬도희: {
            en: "Sky Striker",
            ja: "閃刀姫",
            aliases: ["섬도", "Sky Striker Ace", "閃刀"],
        },
        센츄리온: {
            en: "Centur-Ion",
            ja: "センチュリオン",
            aliases: ["Centurion"],
        },
        스네이크아이: {
            en: "Snake-Eye",
            ja: "スネークアイ",
            aliases: ["Snake Eye", "Snake-Eyes", "죄보", "스네이크아이즈", "뱀눈", "사안"],
        },
        "십이수 FTK": {
            en: "Zoodiac FTK",
            ja: "十二獣FTK",
            aliases: ["십이수 선공원턴", "Zoodiac"],
        },
        십이현람: {
            en: "Zoodiac Radiant Typhoon",
            ja: "十二獣絢嵐",
            aliases: ["십이수 현람"],
        },
        싱크론: {
            en: "Synchron",
            ja: "シンクロン",
            aliases: ["정크도플", "Junk Speeder"],
        },
        야레미: {
            en: "Solfachord Yummy",
            ja: "ドレミヤミー",
            aliases: ["도레미 야미"],
        },
        야미: {
            en: "Yummy",
            ja: "ヤミー",
            aliases: ["Yammy"],
        },
        "야미 트라게": {
            en: "Yummy Tri-Brigade",
            ja: "ヤミー鉄獣",
            aliases: ["야미 트라이브리게이드", "Tri-Brigade Yummy"],
        },
        야미츠루기: {
            en: "Yummy Mitsurugi",
            ja: "ヤミー巳剣",
            aliases: ["야미 미츠루기", "Mitsurugi Yummy"],
        },
        에니아크래프트: {
            en: "Enneacraft",
            ja: "糾罪巧",
            aliases: ["규죄교"],
        },
        엑소시스터: {
            en: "Exosister",
            ja: "エクソシスター",
            aliases: ["엑소"],
        },
        엘펜노츠: {
            en: "Elfnote",
            ja: "エルフェンノーツ",
            aliases: ["요성", "엘펜", "耀聖", "Elvennotes", "Elfnotes"],
        },
        엘펜숲: {
            en: "Elfnote White Forest",
            ja: "エルフェンノーツ白き森",
            aliases: ["엘펜노츠 하얀 숲", "White Forest Elfnote", "White Forest Elvennotes", "Elvennotes White Forest", "耀聖白き森"],
        },
        엘펜튠: {
            en: "Elfnote Kewl Tune",
            ja: "エルフェンノーツキラーチューン",
            aliases: ["엘펜노츠 킬러튠", "KT Elfnote", "Elfnote Killer Tune", "Elvennotes Killer Tune", "耀聖キラーチューン", "エルフェンキラチュ", "エルフーン"],
        },
        염왕: {
            en: "Fire King",
            ja: "炎王",
            aliases: ["Fire Kings", "염왕 스네이크아이"],
        },
        오르페골: {
            en: "Orcust",
            ja: "オルフェゴール",
            aliases: ["오르페"],
        },
        원석백룡: {
            en: "Primite Blue-Eyes",
            ja: "原石青眼",
            aliases: ["Blue-Eyes", "백룡", "푸른 눈", "青眼"],
        },
        유벨: {
            en: "Yubel",
            ja: "ユベル",
            aliases: ["데먼 유벨", "Fiendsmith Yubel"],
        },
        "천년 고티스": {
            en: "Millennium Ghoti",
            ja: "千年ゴーティス",
            aliases: ["고티스", "Ghoti"],
        },
        "천년 사안": {
            en: "Millennium Fiendsmith Snake-Eye",
            ja: "千年スネークアイ",
            aliases: ["천년사안", "천년뱀눈", "천년 데먼스미스 스네이크아이", "Millennium Snake-Eye", "Millennium Snake-Eyes", "Millennium Fiendsmith Snake-Eyes", "千スネ", "千年デモンスミススネークアイ"],
        },
        천배룡: {
            en: "Tenpai Dragon",
            ja: "天盃龍",
            aliases: ["Tenpai", "천배"],
        },
        초중무사: {
            en: "Superheavy Samurai",
            ja: "超重武者",
            aliases: ["SHS", "초중"],
        },
        크리스트론: {
            en: "Crystron",
            ja: "クリストロン",
            aliases: ["수정기교"],
        },
        크샤트리라: {
            en: "Kashtira",
            ja: "クシャトリラ",
            aliases: ["크샤"],
        },
        킬러튠: {
            en: "Kewl Tune",
            ja: "キラーチューン",
            aliases: ["킬튠", "Killer Tune", "KT", "キラチュ"],
        },
        티아라멘츠: {
            en: "Tearlaments",
            ja: "ティアラメンツ",
            aliases: ["티아라", "사세괴"],
        },
        "하얀 숲": {
            en: "White Forest",
            ja: "白き森",
            aliases: ["하얀숲"],
        },
        "해황 머메일": {
            en: "Atlantean Mermail",
            ja: "海皇水精鱗",
            aliases: ["머메일", "해황", "Mermail Atlantean"],
        },
        현람: {
            en: "Radiant Typhoon",
            ja: "絢嵐",
            aliases: ["싸이크론"],
        },
        현람섬도: {
            en: "Radiant Typhoon Sky Striker",
            ja: "絢嵐閃刀姫",
            aliases: ["현람 섬도희"],
        },
        "후공 젬나": {
            en: "Blind Second Gem-Knight",
            ja: "後攻ジェムナイト",
            aliases: ["젬나이트", "Gem-Knight"],
        },
        히어로: {
            en: "HERO",
            ja: "HERO",
            aliases: ["엘리멘틀 히어로", "Elemental HERO", "데스티니 히어로"],
        },
        "GMX": {
            en: "GMX",
            ja: "GMX",
            aliases: ["Genomix", "ジェノミクス"],
        },
        "K9 크리스트론": {
            en: "K9 Crystron",
            ja: "K９クリストロン",
            aliases: ["Crystron K9", "K9クリストロン"],
        },
        "K9술사": {
            en: "K9 Pendulum Magician",
            ja: "K９魔術師",
            aliases: ["K9 마술사", "K9魔術師"],
        },
        "P.U.N.K": {
            en: "P.U.N.K.",
            ja: "P.U.N.K.",
            aliases: ["PUNK", "パンク"],
        },
        "감옥신": {
            en: "Power Patron",
            ja: "獄神",
            aliases: [],
        },
        "감옥신 아르스마그나": {
            en: "Ars Magna Power Patron",
            ja: "獄神＋アルス＝マグナ",
            aliases: ["Power Patron Ars Magna", "獄神アルスマグナ"],
        },
        "감옥신 아르스마그나 아르토메기아": {
            en: "Power Patron Ars Magna Artmage",
            ja: "アルトメギア＋獄神＋アルス＝マグナ",
            aliases: ["Ars Magna Power Patron Artmage"],
        },
        "감옥신 아르토메기아": {
            en: "Power Patron Artmage",
            ja: "獄神＋アルトメギア",
            aliases: [],
        },
        "감옥신 엘펜노츠": {
            en: "Power Patron Elfnote",
            ja: "獄神エルフェンノーツ",
            aliases: [],
        },
        "고티스": {
            en: "Ghoti",
            ja: "ゴーティス",
            aliases: [],
        },
        "공아단": {
            en: "Fur Hire",
            ja: "空牙団",
            aliases: [],
        },
        "낙인 드래곤테일": {
            en: "Dracotail Branded",
            ja: "烙印＋ドラゴンテイル",
            aliases: ["Branded Dracotail", "烙印ドラテ", "烙印ドラゴンテイル"],
        },
        "낙인 블리츠크리크": {
            en: "Branded Blitzclique",
            ja: "烙印＋ブリッツクリーク",
            aliases: ["烙印ブリッツクリーク"],
        },
        "데먼스미스 삼환마": {
            en: "Sacred Beast Fiendsmith",
            ja: "デモンスミス三幻魔",
            aliases: ["Fiendsmith Sacred Beasts"],
        },
        "데먼스미스 스네이크아이": {
            en: "Fiendsmith Snake-Eye",
            ja: "デモンスミススネークアイ",
            aliases: ["Snake-Eye Fiendsmith"],
        },
        "데먼스미스 야미": {
            en: "Yummy Fiendsmith",
            ja: "ヤミー×デモンスミス",
            aliases: ["Fiendsmith Yummy", "デモンスミスヤミー", "スミスヤミー"],
        },
        "데먼스미스 언체인드": {
            en: "Fiendsmith Unchained",
            ja: "デモンスミス破械",
            aliases: [],
        },
        "도레미코드": {
            en: "Solfachord",
            ja: "ドレミコード",
            aliases: [],
        },
        "둠즈": {
            en: "DoomZ",
            ja: "ドゥームズ",
            aliases: ["終刻竜機"],
        },
        "드래곤 링크": {
            en: "Dragon Link",
            ja: "ドラゴンリンク",
            aliases: ["D-Link", "ドラリン"],
        },
        "레이즈문": {
            en: "Raise Moon",
            ja: "レイズ・ムーン",
            aliases: ["레이즈 문", "レイズムーン"],
        },
        "령수": {
            en: "Ritual Beast",
            ja: "霊獣",
            aliases: ["Ritual Beasts"],
        },
        "리빙데드": {
            en: "Call of the Haunted",
            ja: "リビングデッドの呼び声",
            aliases: ["Pumpking: Call of the Haunted", "リビングデッド", "リビデ"],
        },
        "리인제룸": {
            en: "Reindsurm",
            ja: "リインゼルム",
            aliases: ["Reinzwurm"],
        },
        "리인제룸 라이제올": {
            en: "Ryzeal Reindsurm",
            ja: "リインゼルムライゼオル",
            aliases: [],
        },
        "마그넷 아다마시아": {
            en: "Adamancipator Magnet Warrior",
            ja: "磁石の戦士＋アダマシア",
            aliases: ["Magnet Warrior Adamancipator", "マグネット・ウォリアー＋アダマシア"],
        },
        "마기스토스 페어리테일": {
            en: "Magistus Fairy Tail",
            ja: "妖精伝姫マギストス",
            aliases: ["マギストスフェアリーテイル"],
        },
        "마탄환": {
            en: "Magical Musket",
            ja: "魔弾",
            aliases: ["Magical Musketeer"],
        },
        "미츠루기 백아": {
            en: "Mitsurugi Winter Raven",
            ja: "巳剣＋白鴉",
            aliases: ["巳剣白鴉"],
        },
        "미츠루기 야미": {
            en: "Mitsurugi Yummy",
            ja: "巳剣ヤミー",
            aliases: ["Yummy Mitsurugi", "ミツルギヤミー"],
        },
        "미츠루기 엘펜노츠": {
            en: "Elfnote Mitsurugi",
            ja: "巳剣エルフェンノーツ",
            aliases: [],
        },
        "바렛": {
            en: "Rokket",
            ja: "ヴァレット",
            aliases: [],
        },
        "백아": {
            en: "Winter Raven",
            ja: "白鴉",
            aliases: ["White Crow", "はくあ"],
        },
        "백아 사안": {
            en: "Winter Raven Snake-Eye",
            ja: "白鴉スネークアイ",
            aliases: ["Snake-Eye White Crow"],
        },
        "백아 흰숲": {
            en: "Winter Raven White Forest",
            ja: "白鴉白き森",
            aliases: ["백아 하얀 숲"],
        },
        "백아슈트라": {
            en: "Winter Raven Ashtra",
            ja: "白鴉アシュトラ",
            aliases: ["백아 아슈트라", "アシュトラ白鴉"],
        },
        "블랙 매지션": {
            en: "Dark Magician",
            ja: "ブラック・マジシャン",
            aliases: ["블매", "ブラマジ"],
        },
        "블리츠제올": {
            en: "Ryzeal Blitzclique",
            ja: "ブリッツクリークライゼオル",
            aliases: ["Blitzclique Ryzeal", "Blitz Ryz", "ブリッツライゼオル"],
        },
        "블리츠크리크": {
            en: "Blitzclique",
            ja: "ブリッツクリーク",
            aliases: ["Blitzkrieg"],
        },
        "블매 위치크래프트": {
            en: "Dark Magician Witchcrafter",
            ja: "ブラック・マジシャン＋ウィッチクラフト",
            aliases: ["블랙 매지션 위치크래프트", "ブラマジウィッチクラフト"],
        },
        "비포스 비틀트루퍼 리인제룸": {
            en: "Battlewasp Beetrooper Reindsurm",
            ja: "B・F＋ビートルーパー＋リインゼルム",
            aliases: ["B・Fリインゼルム"],
        },
        "빛과 어둠의 의식": {
            en: "Light and Darkness Ritual",
            ja: "光と闇の儀式",
            aliases: ["빛둠", "빛어의", "ROLAD"],
        },
        "빛둠 낙인": {
            en: "Branded Light and Darkness Ritual",
            ja: "光と闇の儀式＋烙印",
            aliases: [],
        },
        "빛둠 낙인드테": {
            en: "Light and Darkness Ritual Dracotail Branded",
            ja: "烙印＋ドラゴンテイル＋光と闇の儀式",
            aliases: ["ROLAD Branded Dracotail"],
        },
        "빛둠 아르스마그나": {
            en: "Ars Magna Light and Darkness Ritual",
            ja: "光と闇の儀式＋アルス＝マグナ",
            aliases: ["光と闇の儀式×アルスマグナ"],
        },
        "삼환마": {
            en: "Sacred Beast",
            ja: "三幻魔",
            aliases: ["Sacred Beasts"],
        },
        "세네트": {
            en: "Zenet",
            ja: "セネト",
            aliases: ["Senet"],
        },
        "소환수": {
            en: "Invoked",
            ja: "召喚獣",
            aliases: [],
        },
        "소환수 페어리테일": {
            en: "Invoked Fairy Tail",
            ja: "妖精伝姫召喚獣",
            aliases: [],
        },
        "시간의 흑마술사": {
            en: "Dark Time Wizard",
            ja: "時の黒魔術師",
            aliases: [],
        },
        "아르스마그나": {
            en: "Ars Magna",
            ja: "アルス＝マグナ",
            aliases: ["Ars = Magna", "アルスマグナ"],
        },
        "아르스마그나 둠즈": {
            en: "Ars Magna DoomZ",
            ja: "アルス＝マグナドゥームズ",
            aliases: [],
        },
        "아르스마그나 엘펜노츠": {
            en: "Ars Magna Elfnote",
            ja: "アルス＝マグナエルフェンノーツ",
            aliases: [],
        },
        "아르토메기아": {
            en: "Artmage",
            ja: "アルトメギア",
            aliases: [],
        },
        "아슈트라": {
            en: "Ashtra",
            ja: "アシュトラ",
            aliases: ["剣鬼"],
        },
        "야미 도레미": {
            en: "Yummy Solfachord",
            ja: "ドレミコードヤミー",
            aliases: ["Solfachord Yummy", "ドレミヤミー"],
        },
        "열차": {
            en: "Train",
            ja: "列車",
            aliases: ["Trains", "Railway"],
        },
        "열차 FTK": {
            en: "Train FTK",
            ja: "列車FTK",
            aliases: ["列車先攻ワンキル"],
        },
        "오르페골 팬나": {
            en: "Phantom Knights Orcust",
            ja: "幻影オルフェゴール",
            aliases: ["오르페골 팬텀나이츠", "Orcust Phantom Knights"],
        },
        "위치크래프트": {
            en: "Witchcrafter",
            ja: "ウィッチクラフト",
            aliases: [],
        },
        "육화": {
            en: "Rikka",
            ja: "六花",
            aliases: [],
        },
        "이해△": {
            en: "Trirealm Rift",
            ja: "異解△",
            aliases: ["イカイ"],
        },
        "참기": {
            en: "Mathmech",
            ja: "斬機",
            aliases: [],
        },
        "천년 스네이크아이": {
            en: "Millennium Snake-Eye",
            ja: "千スネ",
            aliases: ["Millennium Snake-Eyes", "千年スネークアイ"],
        },
        "초량": {
            en: "Super Quant",
            ja: "超量",
            aliases: [],
        },
        "커튼 야미": {
            en: "Dark Magician Yummy",
            ja: "カーテンヤミー",
            aliases: ["DM Yummy", "Dark Magical Curtain", "黒魔導のカーテン"],
        },
        "크라운클랜": {
            en: "Clown Crew",
            ja: "道化の一座",
            aliases: ["Clown Clan", "クラウンクラン"],
        },
        "테라나이트": {
            en: "tellarknight",
            ja: "テラナイト",
            aliases: [],
        },
        "툰": {
            en: "Toon",
            ja: "トゥーン",
            aliases: [],
        },
        "트라브 야미": {
            en: "Tri-Brigade Yummy",
            ja: "ヤミー鉄獣戦線",
            aliases: ["Yummy Tri-Brigade", "鉄獣ヤミー"],
        },
        "팬텀나이츠": {
            en: "The Phantom Knights",
            ja: "幻影騎士団",
            aliases: ["팬나", "Phantom Knights", "ファントムナイツ"],
        },
        "팬혐맬": {
            en: "Phantom Knights Radiant Typhoon Maliss",
            ja: "幻影騎士団＋絢嵐＋M∀LICE",
            aliases: ["팬나 현람 맬리스", "絢嵐マリス"],
        },
        "페어리테일": {
            en: "Fairy Tail",
            ja: "妖精伝姫",
            aliases: ["フェアリーテイル"],
        },
        "해피 아마조네스": {
            en: "Harpie Amazoness",
            ja: "ハーピィ＋アマゾネス",
            aliases: ["ハーピィアマゾネス"],
        },
        "황금궤 페어리테일": {
            en: "Shining Sarcophagus Fairy Tail",
            ja: "黄金櫃型妖精伝姫",
            aliases: ["光の黄金櫃"],
        },
        기타: {
            en: "Other",
            ja: "その他",
            aliases: ["Others", "Misc"],
        },
        비공개: {
            en: "Private",
            ja: "非公開",
            aliases: ["Hidden", "Unknown"],
        },
    };

function translationFor(key: string): DeckTranslationEntry | undefined {
    return Object.prototype.hasOwnProperty.call(DECK_TRANSLATIONS, key) ? DECK_TRANSLATIONS[key] : undefined;
}

/** 정본 한국어 덱 키에 대한 활성 언어 표시명을 반환한다. 사전에 없으면 원문 키를 반환한다. */
export function formatDeckName(
    deckKey: string,
    language: UiLanguage | string | undefined = "ko",
    themes: ThemeKeys = bundledThemes,
): string {
    const cleaned = deckKey.trim();
    if (!cleaned) {
        return "";
    }
    const lang = parseUiLanguage(language);
    if (lang === "ko") {
        return cleaned;
    }
    const keys = parseDeck(cleaned, themes);
    if (keys.length) return keys.map(key => translationFor(key)?.[lang] || key).join(" ");
    const entry = translationFor(cleaned);
    if (!entry) {
        return cleaned;
    }
    const localized = lang === "en" ? entry.en : entry.ja;
    return localized || cleaned;
}

/** 정본 한국어 덱 키에 연결된 모든 다국어 표시명과 검색 별칭 목록을 반환한다. */
export function getDeckSearchTerms(deckKey: string): string[] {
    const cleaned = deckKey.trim();
    if (!cleaned) {
        return [];
    }
    const terms: string[] = [cleaned];
    const entry = translationFor(cleaned);
    if (entry) {
        for (const item of [entry.en, entry.ja, ...entry.aliases]) {
            const candidate = item.trim();
            if (candidate && !terms.includes(candidate)) {
                terms.push(candidate);
            }
        }
    }
    return terms;
}

function normalizeDeckSearch(value: string): string {
    return value.normalize("NFKC").trim().toLowerCase();
}

export function matchesDeckSearch(deckKey: string, query: string): boolean {
    const needle = normalizeDeckSearch(query);
    return !needle || getDeckSearchTerms(deckKey).some((term) =>
        normalizeDeckSearch(term).includes(needle),
    );
}
