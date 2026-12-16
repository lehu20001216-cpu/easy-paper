"""Comprehensive unit and end-to-end tests for easy-paper v6."""

from __future__ import annotations

import copy
import io
import json
import re
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

import pdf2md
from easy_paper.batch import batch_prepare
from easy_paper.cli import build_parser
from easy_paper.cli import main as cli_main
from easy_paper.compiler import (
    DEFAULT_THEME,
    THEMES,
    compile_from_text,
    compile_ir_to_pdf,
    resolve_theme,
)
from easy_paper.cropper import (
    DEFAULT_PADDING,
    clamp_and_pad_bbox,
    crop_figure,
    load_pymupdf,
    render_key_pages,
)
from easy_paper.fetch import (
    FetchError,
    download_pdf,
    is_remote_source,
    normalize_source_url,
)
from easy_paper.ir_extract import IRExtractionError, extract_ir_json
from easy_paper.ir_schema import (
    EPISTEMIC_TAGS,
    PAPER_TYPES,
    REVIEW_ATTRIBUTIONS,
    SCHEMA_VERSION,
    WRITING_MOVE_TYPES,
    IRValidationError,
    validate_ir,
)
from easy_paper.prepare import (
    build_prefilled_prompt,
    load_prompt_template,
    prepare_paper,
    select_key_pages,
)
from save_guide import save_guide


def _make_sample_academic_pdf(dest: Path, *, review: bool = False) -> Path:
    """Create a realistic multi-page PDF with text, captions, and vector figures."""
    pymupdf = load_pymupdf()
    doc = pymupdf.open()

    # Page 1: Title + Abstract + Intro
    p1 = doc.new_page(width=595, height=842)
    title = (
        "Microstate Dynamics Across Neurodevelopmental Conditions: A Critical Review"
        if review
        else "Age-Related Modulation of Cognitive Control ERP Components in Go/NoGo Tasks"
    )
    p1.insert_text((50, 70), title, fontsize=14)
    p1.insert_text(
        (50, 100), "Jane Doe, Wei Zhang (2026) · Journal of Cognitive Neuroscience", fontsize=10
    )
    p1.insert_text((50, 140), "1. Introduction", fontsize=12)
    p1.insert_text(
        (50, 165),
        "Cognitive control develops markedly across childhood and declines in aging.\n"
        "All participants gave written informed consent prior to EEG recording."
        if not review
        else "This review synthesizes 15 years of EEG microstate studies across clinical cohorts.",
        fontsize=10,
    )

    # Page 2: Vector chart (Fig. 1) + caption
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text(
        (50, 60), "2. Results" if not review else "2. Taxonomy of Theoretical Schools", fontsize=12
    )
    chart_rect = pymupdf.Rect(60, 110, 535, 360)
    p2.draw_rect(chart_rect, color=(0.1, 0.2, 0.4), fill=(0.95, 0.97, 1.0), width=1.5)
    p2.draw_line((110, 320), (500, 320), color=(0, 0, 0), width=1.2)
    p2.draw_line((110, 140), (110, 320), color=(0, 0, 0), width=1.2)
    bar_colors = [(0.15, 0.45, 0.75), (0.85, 0.45, 0.15), (0.15, 0.65, 0.55)]
    bar_heights = [110, 155, 85]
    bar_labels = (
        ["Young", "Middle", "Older"] if not review else ["School A", "School B", "School C"]
    )
    for idx, (h, col, lbl) in enumerate(zip(bar_heights, bar_colors, bar_labels, strict=True)):
        x0 = 155 + idx * 115
        r = pymupdf.Rect(x0, 320 - h, x0 + 60, 320)
        p2.draw_rect(r, color=col, fill=col)
        p2.insert_text((x0 + 6, 338), lbl, fontsize=10)
    p2.insert_text(
        (130, 130),
        "Fig. 1. Mean P300 Amplitude (uV) Across Groups"
        if not review
        else "Fig. 1. Three Competing Microstate Frameworks",
        fontsize=11,
    )
    p2.insert_text(
        (50, 390),
        "Fig. 1. Grand-average N2/P300 amplitude modulation across age groups (p < 0.001)."
        if not review
        else "Fig. 1. Conceptual organization of three competing microstate schools.",
        fontsize=10,
    )

    # Page 3: References
    p3 = doc.new_page(width=595, height=842)
    p3.insert_text((50, 60), "References", fontsize=12)
    y = 90
    for i in range(1, 12):
        p3.insert_text(
            (50, y),
            f"{i}. Smith, J. A., & Lee, K. (20{10 + i % 10}). Neural markers of control. NeuroImage {i}: 100-120.",
            fontsize=9,
        )
        y += 20

    doc.save(str(dest))
    doc.close()
    return dest


def _sample_empirical_ir(n_pages: int = 3) -> dict:
    return {
        "schema": SCHEMA_VERSION,
        "paper": {
            "title": "Age-Related Modulation of Cognitive Control ERP Components (#tag $x$ @ref *bold* _it_ <ok> \\slash [br])",
            "authors": ["Jane Doe", "Wei Zhang"],
            "year": 2026,
            "venue": "Journal of Cognitive Neuroscience",
            "doi": "10.1162/jocn_a_09999",
            "n_pages": n_pages,
            "paper_type": "empirical",
        },
        "extraction_warnings": [
            "Table 2 原始提取存在上标脱落（10⁻³ 曾显示为 10 3），已依据原 PDF 核对修正。"
        ],
        "executive_brief": {
            "one_line_takeaway": "在视觉 Go/NoGo 任务中，老年组 NoGo-P300 潜伏期显著延长且额叶波幅前移，而早期冲突监测 N2 未见组间交互；横断面设计仅支持年龄相关性而非因果代偿机制。",
            "triage_verdict": "若你关注 ERP 成分分离（N2 vs. P300）或老龄化前移假说，建议精读第 2 页并核对 Fig. 1；若需因果干预证据，本篇不适用。",
            "epistemic_tags": ["[相关性]", "[原研究结果]"],
            "key_numbers": [
                "N = 120 (3 × 40)",
                "η² = 0.24, p < 10⁻³",
                "阈值 ±100 μV",
                "α ≤ 0.01, r ≥ 0.45",
            ],
        },
        "background_threads": [
            {
                "label": "既有老龄化文献将冲突监测（N2）与反应抑制（P300）混为一谈",
                "summary": "多数早期 Go/NoGo 研究仅报告单一波幅指标或单一电极簇，难以区分老年期抑制控制变化究竟源于早期冲突监测受损，还是晚期反应执行重组。",
                "epistemic_tag": "[原研究结果]",
                "pages": [1],
            },
            {
                "label": "前额叶波幅增强常被预设为“功能代偿”，但缺乏行为收益验证",
                "summary": "前移现象（PASA / anteriorization）在文献中常被解读为代偿机制，却鲜少在同一批被试中检验额叶 P300 增强是否伴随更高的任务正确率。",
                "epistemic_tag": "[方法局限]",
                "pages": [1, 2],
            },
        ],
        "research_questions": [
            {
                "id": "RQ1",
                "question": "横跨青年、中年与老年群体时，NoGo-N2 与 NoGo-P300 是否呈现分离的年龄轨迹？",
                "claims": [
                    {
                        "claim": "老年组 NoGo-P300 在前额叶增强而顶叶减弱，潜伏期随年龄递增。",
                        "evidence": "N = 120（每组 40 人）；额叶 P300 波幅组别 × 条件交互 η² = 0.24, p < 10⁻³；潜伏期每十年延长 12.4 ± 3.1 ms。",
                        "boundary": "横断面分组设计且未控制教育年限与反应时基线，无法排除队列效应（cohort effect）。",
                        "epistemic_tag": "[相关性]",
                        "review_attribution": None,
                        "pages": [2],
                    },
                    {
                        "claim": "早期冲突监测成分 NoGo-N2 的条件效应在三组间未检出显著差异。",
                        "evidence": "组别 × 条件交互 F(2, 117) = 1.42, p = .25（p ≥ .05），未达到 α ≤ 0.01 显著性阈值。",
                        "boundary": "未做等效性检验（TOST），统计不显著不能等价于证明年龄对 N2 毫无影响。",
                        "epistemic_tag": "[原研究结果]",
                        "review_attribution": None,
                        "pages": [2],
                    },
                ],
            },
            {
                "id": "RQ2",
                "question": "老年组前额叶 P300 增强是否对应更高的抑制控制行为表现？",
                "claims": [
                    {
                        "claim": "额叶 P300 增强并未伴随更高的 Go/NoGo 正确率，难以直接确立功能代偿。",
                        "evidence": "老年组内额叶 P300 波幅与 NoGo 正确率相关 r = 0.08, p > .05（低于预期的 r ≥ 0.45 强关联）。",
                        "boundary": "天花板效应可能压缩了正确率方差，仍需结合反应时变异性或高负荷任务检验。",
                        "epistemic_tag": "[作者推断]",
                        "review_attribution": None,
                        "pages": [2],
                    }
                ],
            },
        ],
        "review_axes": [],
        "methodology_or_framework": {
            "title": "三、实验设计与统计参数（Visual Go/NoGo + 64-ch EEG）",
            "summary": "横断面招募 120 名健康成人完成视觉 Go/NoGo 任务，同步采集 64 导联 EEG，采用线性混合效应模型检验组别 × 条件交互。",
            "steps": [
                "被试分组：青年（20–30 岁）、中年（40–55 岁）、老年（65–78 岁）各 40 人（2 × 3 因子设计）。",
                "脑电预处理：采样率 500 Hz，0.1–30 Hz 带通滤波，伪迹剔除阈值 ±100 μV。特殊符号测试：#hash $dollar$ @at *star* _under_ <lt> \\backslash。",
            ],
            "pages": [1, 2],
            "table": {
                "headers": ["成分 Component", "核心指标", "统计量", "边界备注"],
                "rows": [
                    ["NoGo-P300", "前额叶波幅", "η² = 0.24, p < 10⁻³", "横断面相关，未控教育年限"],
                    [
                        "NoGo-N2",
                        "组别×条件交互",
                        "F(2,117) = 1.42, p = .25",
                        "未检出差异 ≠ 排除差异",
                    ],
                ],
            },
        },
        "deep_dive": [
            {
                "heading": "神经前移与行为正确率解耦：代偿假说仍需纵向与干预证据",
                "pages": [2],
                "summary": "作者将前额叶 P300 增强解释为“神经代偿”，但该推断缺少行为表现正向关联的直接支持。",
                "blocks": [
                    {
                        "title": "代偿假说 vs. 神经去分化（Dedifferentiation）",
                        "epistemic_tag": "[作者推断]",
                        "page": 2,
                        "content": "老年组前额叶 P300 增强并未伴随更高的 Go/NoGo 正确率（r = 0.08, p > .05），因此“代偿”属于作者基于既有文献的理论推断，而非本实验直接证实的因果机制。",
                        "bullets": [
                            "若前额叶激活仅反映选择性招募能力下降（去分化），同样会产生相似的额叶波幅升高。"
                        ],
                    }
                ],
            }
        ],
        "figures": [
            {
                "id": "Fig. 1",
                "title": "三组被试 NoGo-P300 平均波幅对比",
                "page": 2,
                "inspected": True,
                "bbox": [0.09, 0.12, 0.91, 0.425],
                "what_to_look_at": "先看纵轴单位（μV）与三组柱状图高度差，重点比较 Middle 与 Older 组在额叶导联上的幅值反转。",
            },
            {
                "id": "Table 2",
                "title": "补充回归模型系数（未提供页面截图）",
                "page": 2,
                "inspected": False,
                "bbox": None,
                "what_to_look_at": "依据正文转述（未视觉核验）：核对原文 PDF 第 2 页中控制反应时后的标准化系数与 p < .05 阈值。",
            },
        ],
        "writing_exercises": [
            {
                "move_type": "Results",
                "move_name": "克制报告非显著交互作用（Bounded Null Reporting）",
                "page": 2,
                "source_sentence": "We observed no statistically significant Group x Condition interaction for N2 amplitude (p = .25).",
                "problem_solved": "帮助读者区分“未检测到显著差异”与“证明两组完全相同”，避免统计功效不足时下绝对结论。",
                "transfer_rule": "当交互项 p ≥ .05 且未进行等效性检验（TOST）时，使用 'observed no statistically significant ...' 而非 'ruled out'。",
                "caution": "切勿改写成 'Age had no effect on N2 conflict monitoring'，这会错误地把零假设未拒绝当作无效应证明。",
                "practice_prompt": "假设你的实验比较高/低负荷条件下的两组反应时，交互项 F(1, 58) = 0.94, p = .34。请用 1 句克制的学术英文报告该结果。",
            }
        ],
        "socratic_hooks": {
            "deep_dive_questions": [
                "如果前额叶 P300 增强真的代表代偿机制，它应该和行为正确率呈现怎样的相关方向？",
                "横断面研究与纵向追踪在区分“年龄效应”与“队列效应”上的核心差别是什么？",
            ],
            "grading_rubric": [
                "确认英文练习句未使用 causal verb（如 causes / drives / proves）描述横断面相关结果。",
                "确认非显著结果保留了统计量或检验条件，未声称证明了零效应。",
            ],
        },
    }


def _sample_review_ir(n_pages: int = 3) -> dict:
    return {
        "schema": SCHEMA_VERSION,
        "paper": {
            "title": "Microstate Dynamics Across Neurodevelopmental Conditions: A Critical Review",
            "authors": ["Jane Doe", "Wei Zhang"],
            "year": 2026,
            "venue": "Neuroscience & Biobehavioral Reviews",
            "doi": None,
            "n_pages": n_pages,
            "paper_type": "review",
        },
        "extraction_warnings": [],
        "executive_brief": {
            "one_line_takeaway": "本综述按“时间参数—空间拓扑—临床特异性”三轴梳理 15 年脑电微状态研究，指出跨诊断重叠度高，单一微状态指标尚不足以作为疾病特异性生物标志物。",
            "triage_verdict": "适合快速建立脑电微状态领域的三大学派地图；若需引用具体效应量或样本细节，必须回溯对应原始实证论文。",
            "epistemic_tags": ["[综述作者观点·未核原文]", "[领域共识]"],
            "key_numbers": [
                "时间跨度 15 年",
                "3 大方法学派",
                "微状态 C 跨诊断重叠",
            ],
        },
        "background_threads": [
            {
                "label": "预处理与聚类数不统一导致微状态临床文献结论彼此冲突",
                "summary": "各实验室在滤波带宽、参考电极与聚类数（固定 4 类 vs. 数据驱动 k 类）上的差异，使得跨研究的微状态拓扑对应关系难以直接比较。",
                "epistemic_tag": "[方法局限]",
                "pages": [1],
            }
        ],
        "research_questions": [],
        "review_axes": [
            {
                "axis": "固定四类模板便于横向比较，但可能掩盖临床亚组拓扑异质性",
                "summary": "综述作者认为经典 A/B/C/D 四类模板虽是领域通用语言，但在神经发育障碍亚群中会折叠掉高维空间差异。",
                "review_attribution": "b",
                "epistemic_tag": "[综述作者观点·未核原文]",
                "pages": [2],
                "key_points": [
                    "属于综述作者对方法路线的评述立场，原研究作者未必认同统一放弃四类模板。"
                ],
            },
            {
                "axis": "微状态 C 异常呈现跨诊断非特异性，尚不足以单独用于临床鉴别",
                "summary": "多项独立研究均报告微状态 C 持续时间与覆盖率升高同时见于多种精神与神经发育障碍，学界普遍认可单一微状态指标缺乏诊断特异性。",
                "review_attribution": "c",
                "epistemic_tag": "[领域共识]",
                "pages": [2],
                "key_points": [],
            },
            {
                "axis": "静息态闭眼范式下多篇原研究报告微状态 D 持续时间缩短",
                "summary": "据综述转述，多篇原研究观察到微状态 D 持续时间与症状严重度呈负相关（p < .05），但均为横断面关联且具体样本量与伪迹阈值需核对原文。",
                "review_attribution": "a",
                "epistemic_tag": "[相关性]",
                "pages": [2],
                "key_points": [],
            },
        ],
        "methodology_or_framework": {
            "title": "三、综述组织框架（叙事综述，无定量元分析池化）",
            "summary": "本文为叙事性综述（narrative review），不采集新被试数据，也不做定量效应量合并；作者按经典四类模板学派、高维数据驱动聚类学派与动态转移概率学派三个维度归类近 15 年文献。",
            "steps": [
                "维度一：空间模板选择（固定 A/B/C/D vs. 数据驱动最优聚类数）。",
                "维度二：时间动态指标（持续时间 duration、覆盖率 coverage、转移概率 transition probability）。",
            ],
            "pages": [1, 2],
            "table": None,
        },
        "deep_dive": [],
        "figures": [
            {
                "id": "Fig. 1",
                "title": "三大脑电微状态学派框架对比图",
                "page": 2,
                "inspected": True,
                "bbox": [0.09, 0.12, 0.91, 0.425],
                "what_to_look_at": "对比 School A / B / C 三条纵柱对应的核心假设维度，辨别综述作者如何划分不同研究传统。",
            }
        ],
        "writing_exercises": [
            {
                "move_type": "Synthesis",
                "move_name": "区分跨研究收敛与方法学异质性（Separating Convergence from Heterogeneity）",
                "page": 1,
                "source_sentence": "This review synthesizes 15 years of EEG microstate studies across clinical cohorts.",
                "problem_solved": "在综述开头清晰界定整合范围与对象，不暗示进行了定量元分析或原始数据采集。",
                "transfer_rule": "撰写叙事综述（narrative review）时，用 synthesizes / organizes 而非 meta-analyzes 或 establishes causal links。",
                "caution": None,
                "practice_prompt": "请用 1 句英文为你熟悉领域的叙事综述写一句开篇定位句，明确时间范围与研究对象，并避免夸大为因果定论。",
            }
        ],
        "socratic_hooks": {
            "deep_dive_questions": [
                "在综述中，如何区分“(b) 综述作者观点”与“(c) 领域共识”？如果混淆二者会对你的文献综述写作造成什么风险？"
            ],
            "grading_rubric": [
                "检查英文定位句是否准确匹配综述类型，未错误暗示开展了定量元分析或因果验证。"
            ],
        },
    }


class TestIRExtraction(unittest.TestCase):
    def test_pure_json_and_bom(self):
        payload = _sample_empirical_ir()
        raw = "\ufeff  \n" + json.dumps(payload, ensure_ascii=False) + "\n"
        parsed = extract_ir_json(raw)
        self.assertEqual(parsed["schema"], SCHEMA_VERSION)

    def test_fenced_json_with_surrounding_prose(self):
        payload = _sample_empirical_ir()
        raw = (
            "好的，我已经仔细阅读了论文和页面截图，下面是生成的 guide-ir/v6：\n\n"
            "```json\n"
            + json.dumps(payload, ensure_ascii=False, indent=2)
            + "\n```\n\n希望这份指南对你有帮助！如需修改请告诉我。"
        )
        parsed = extract_ir_json(raw)
        self.assertEqual(parsed["paper"]["paper_type"], "empirical")

    def test_multiple_blocks_prefers_guide_ir(self):
        payload = _sample_review_ir()
        raw = (
            '先展示一个小配置：\n```json\n{"note": "example"}\n```\n'
            "以下是完整的精读指南 IR：\n```\n" + json.dumps(payload, ensure_ascii=False) + "\n```\n"
        )
        parsed = extract_ir_json(raw)
        self.assertEqual(parsed["paper"]["paper_type"], "review")

    def test_unfenced_json_with_braces_in_prose(self):
        payload = _sample_empirical_ir()
        raw = (
            "Note {not valid json} before output:\n"
            + json.dumps(payload, ensure_ascii=False)
            + "\nTrailing remark {also not json}."
        )
        parsed = extract_ir_json(raw)
        self.assertEqual(parsed["schema"], SCHEMA_VERSION)

    def test_invalid_text_raises(self):
        with self.assertRaises(IRExtractionError):
            extract_ir_json("Here is my summary without any JSON at all.")
        with self.assertRaises(IRExtractionError):
            extract_ir_json("   ")


class TestIRSchemaValidation(unittest.TestCase):
    def test_valid_empirical_and_review(self):
        emp = validate_ir(_sample_empirical_ir(n_pages=3), n_pages=3)
        self.assertEqual(emp["paper"]["paper_type"], "empirical")
        rev = validate_ir(_sample_review_ir(n_pages=3), n_pages=3)
        self.assertEqual(rev["paper"]["paper_type"], "review")

    def test_bare_epistemic_tag_normalized(self):
        ir = _sample_empirical_ir()
        ir["executive_brief"]["epistemic_tags"] = ["相关性", "[原研究结果]"]
        ir["research_questions"][0]["claims"][0]["epistemic_tag"] = "相关性"
        norm = validate_ir(ir, n_pages=3)
        self.assertEqual(norm["executive_brief"]["epistemic_tags"], ["[相关性]", "[原研究结果]"])
        self.assertEqual(norm["research_questions"][0]["claims"][0]["epistemic_tag"], "[相关性]")

    def test_invalid_enums_and_missing_fields(self):
        ir = _sample_empirical_ir()
        ir["schema"] = "guide-ir/v5"
        ir["paper"]["paper_type"] = "blog_post"
        ir["executive_brief"]["epistemic_tags"] = ["[瞎编标签]"]
        ir["research_questions"][0]["claims"][0]["review_attribution"] = "z"
        ir["writing_exercises"][0]["move_type"] = "Conclusion"
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, n_pages=3)
        msg = str(ctx.exception)
        self.assertIn("schema", msg)
        self.assertIn("paper.paper_type", msg)
        self.assertIn("epistemic_tags", msg)
        self.assertIn("review_attribution", msg)
        self.assertIn("move_type", msg)

    def test_requires_research_questions_or_review_axes(self):
        ir = _sample_empirical_ir()
        ir["research_questions"] = []
        ir["review_axes"] = []
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, n_pages=3)
        self.assertIn("research_questions / review_axes", str(ctx.exception))

    def test_page_bounds_and_non_int_page(self):
        ir = _sample_empirical_ir(n_pages=3)
        ir["figures"][0]["page"] = 5  # > n_pages
        ir["writing_exercises"][0]["page"] = "1-2"
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, n_pages=3)
        msg = str(ctx.exception)
        self.assertIn("exceeds document page count", msg)
        self.assertIn("must be an integer", msg)

    def test_invalid_bboxes(self):
        for bad_bbox in (
            [0.5, 0.2, 0.4, 0.8],
            [0.1, 0.8, 0.9, 0.2],
            [-0.1, 0.1, 0.5, 0.5],
            [0.1, 0.1, 1.2, 0.5],
            [0.1, 0.1, 0.102, 0.5],
            [0.1, 0.2, 0.3],
        ):
            ir = copy.deepcopy(_sample_empirical_ir())
            ir["figures"][0]["bbox"] = bad_bbox
            with self.assertRaises(IRValidationError, msg=f"Should reject {bad_bbox}"):
                validate_ir(ir, n_pages=3)

    def test_null_optional_lists_normalized(self):
        ir = _sample_empirical_ir(n_pages=3)
        ir["extraction_warnings"] = None
        ir["executive_brief"]["epistemic_tags"] = None
        ir["executive_brief"]["key_numbers"] = None
        ir["background_threads"][0]["pages"] = None
        ir["research_questions"][0]["claims"][0]["pages"] = None
        ir["review_axes"] = None
        ir["methodology_or_framework"]["steps"] = None
        ir["methodology_or_framework"]["pages"] = None
        ir["deep_dive"][0]["blocks"] = None
        ir["deep_dive"][0]["pages"] = None
        ir["figures"] = None
        ir["socratic_hooks"] = {
            "deep_dive_questions": None,
            "grading_rubric": None,
        }
        norm = validate_ir(ir, n_pages=3)
        self.assertEqual(norm["extraction_warnings"], [])
        self.assertEqual(norm["executive_brief"]["epistemic_tags"], [])
        self.assertEqual(norm["executive_brief"]["key_numbers"], [])
        self.assertEqual(norm["background_threads"][0]["pages"], [])
        self.assertEqual(norm["research_questions"][0]["claims"][0]["pages"], [])
        self.assertEqual(norm["review_axes"], [])
        self.assertEqual(norm["methodology_or_framework"]["steps"], [])
        self.assertEqual(norm["methodology_or_framework"]["pages"], [])
        self.assertEqual(norm["deep_dive"][0]["blocks"], [])
        self.assertEqual(norm["deep_dive"][0]["pages"], [])
        self.assertEqual(norm["figures"], [])
        self.assertEqual(norm["socratic_hooks"]["deep_dive_questions"], [])
        self.assertEqual(norm["socratic_hooks"]["grading_rubric"], [])

    def test_table_validation_and_null_normalization(self):
        ir = _sample_empirical_ir(n_pages=3)
        ir["methodology_or_framework"]["table"] = {
            "headers": ["Col A", "Col B"],
            "rows": [["x", None], [123, 4.5]],
        }
        norm = validate_ir(ir, n_pages=3)
        self.assertEqual(
            norm["methodology_or_framework"]["table"]["rows"],
            [["x", "—"], [123, 4.5]],
        )

        ir_null = _sample_empirical_ir(n_pages=3)
        ir_null["methodology_or_framework"]["table"] = {"headers": None, "rows": None}
        norm_null = validate_ir(ir_null, n_pages=3)
        self.assertEqual(
            norm_null["methodology_or_framework"]["table"], {"headers": [], "rows": []}
        )

        for bad_table in (
            "not-a-dict",
            ["a", "b"],
            {"headers": "not-a-list", "rows": []},
            {"headers": ["a"], "rows": "not-a-list"},
            {"headers": ["a"], "rows": ["not-a-row-list"]},
            {"headers": ["a"], "rows": [[{"nested": "bad"}]]},
        ):
            bad_ir = _sample_empirical_ir(n_pages=3)
            bad_ir["methodology_or_framework"]["table"] = bad_table
            with self.assertRaises(IRValidationError, msg=f"Should reject table={bad_table!r}"):
                validate_ir(bad_ir, n_pages=3)

    def test_non_string_optional_fields_rejected(self):
        ir = _sample_empirical_ir(n_pages=3)
        ir["paper"]["venue"] = 2026
        ir["paper"]["doi"] = ["10.1234/abc"]
        ir["research_questions"][0]["id"] = 1
        ir["methodology_or_framework"]["title"] = False
        ir["deep_dive"][0]["blocks"][0]["title"] = {"bad": True}
        ir["figures"][0]["title"] = 42
        ir["writing_exercises"][0]["move_name"] = False
        ir["writing_exercises"][0]["caution"] = 3.14
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir, n_pages=3)
        msg = str(ctx.exception)
        for field in (
            "paper.venue",
            "paper.doi",
            "research_questions[0].id",
            "methodology_or_framework.title",
            "deep_dive[0].blocks[0].title",
            "figures[0].title",
            "writing_exercises[0].move_name",
            "writing_exercises[0].caution",
        ):
            self.assertIn(field, msg)


class TestBinarySaveGuide(unittest.TestCase):
    def test_binary_pdf_versioning_preserves_bytes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            draft = root / "draft.pdf"
            target = root / "guides" / "doe-2026.pdf"
            payloads = [
                b"%PDF-1.7\n\x00\xfe\xff version 1 binary payload",
                b"%PDF-1.7\n\x00\xfe\xff version 2 binary payload",
                b"%PDF-1.7\n\x00\xfe\xff version 3 binary payload",
            ]
            saved = []
            for blob in payloads:
                draft.write_bytes(blob)
                saved.append(save_guide(draft, target))
            self.assertEqual(
                [p.name for p in saved],
                ["doe-2026.pdf", "doe-2026-r2.pdf", "doe-2026-r3.pdf"],
            )
            self.assertEqual([p.read_bytes() for p in saved], payloads)


class TestCropper(unittest.TestCase):
    def test_default_padding_tightened_to_006(self):
        self.assertAlmostEqual(DEFAULT_PADDING, 0.006, places=6)
        px0, py0, px1, py1 = clamp_and_pad_bbox([0.1, 0.2, 0.9, 0.8])
        self.assertAlmostEqual(px0, 0.094, places=6)
        self.assertAlmostEqual(py0, 0.194, places=6)
        self.assertAlmostEqual(px1, 0.906, places=6)
        self.assertAlmostEqual(py1, 0.806, places=6)

        parser = build_parser()
        args = parser.parse_args(["compile", "dummy.json"])
        self.assertAlmostEqual(args.padding, 0.006, places=6)
        args_override = parser.parse_args(["compile", "dummy.json", "--padding", "0.012"])
        self.assertAlmostEqual(args_override.padding, 0.012, places=6)

    def test_clamp_and_pad_edges(self):
        px0, py0, px1, py1 = clamp_and_pad_bbox([0.005, 0.005, 0.995, 0.995], padding=0.02)
        self.assertEqual((px0, py0, px1, py1), (0.0, 0.0, 1.0, 1.0))

    def test_render_and_crop_real_pdf(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = _make_sample_academic_pdf(root / "paper.pdf")
            pngs = render_key_pages(pdf, [2], root / "pages", dpi=150)
            self.assertEqual(len(pngs), 1)
            self.assertTrue(pngs[0].is_file())

            cropped = crop_figure(
                pdf, page=2, bbox=[0.09, 0.12, 0.91, 0.44], out_path=root / "crop.png", dpi=200
            )
            self.assertTrue(cropped.is_file())
            with Image.open(cropped) as im:
                self.assertGreater(im.width, 400)
                self.assertGreater(im.height, 200)


class TestPrepareHandoff(unittest.TestCase):
    def test_prepare_generates_handoff_bundle(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = _make_sample_academic_pdf(root / "doe-2026.pdf")
            extracted = prepare_paper(pdf, out_root=root / "extracted", dpi=150)
            handoff = extracted / "handoff"
            for name in ("body.md", "meta.json", "figures.json", "PROMPT.md", "README_HANDOFF.txt"):
                self.assertTrue((handoff / name).is_file(), f"Missing {name} in handoff/")
            pngs = list(handoff.glob("page-*.png"))
            self.assertGreaterEqual(len(pngs), 1)
            prompt_text = (handoff / "PROMPT.md").read_text(encoding="utf-8")
            self.assertIn(SCHEMA_VERSION, prompt_text)
            self.assertIn("`n_pages`", prompt_text)

    def test_prepare_rerun_cleans_stale_page_pngs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = _make_sample_academic_pdf(root / "doe-2026.pdf")
            extracted = prepare_paper(
                pdf, out_root=root / "extracted", dpi=150, explicit_pages=[1, 2, 3]
            )
            handoff = extracted / "handoff"
            pages_dir = extracted / "pages"
            self.assertEqual(
                sorted(p.name for p in handoff.glob("page-*.png")),
                ["page-001.png", "page-002.png", "page-003.png"],
            )
            prepare_paper(pdf, out_root=root / "extracted", dpi=150, explicit_pages=[2])
            self.assertEqual(
                sorted(p.name for p in handoff.glob("page-*.png")),
                ["page-002.png"],
            )
            self.assertEqual(
                sorted(p.name for p in pages_dir.glob("page-*.png")),
                ["page-002.png"],
            )


class TestCompileEndToEnd(unittest.TestCase):
    def test_compile_empirical_and_review_to_pdf(self):
        pymupdf = load_pymupdf()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Empirical paper (wrapped in prose + ```json fence)
            emp_pdf = _make_sample_academic_pdf(root / "empirical.pdf", review=False)
            emp_raw = (
                "以下是模型输出：\n```json\n"
                + json.dumps(_sample_empirical_ir(), ensure_ascii=False)
                + "\n```\n完成！"
            )
            out_emp, warn_emp = compile_from_text(
                emp_raw,
                output_pdf=root / "guides" / "empirical-guide.pdf",
                pdf_path=emp_pdf,
            )
            self.assertEqual(warn_emp, [], f"Unexpected warnings: {warn_emp}")
            self.assertTrue(out_emp.is_file())

            with pymupdf.open(str(out_emp)) as doc:
                self.assertGreaterEqual(len(doc), 2)
                p1_text = doc[0].get_text()
                full_text = "\n".join(page.get_text() for page in doc)
                # Page-flow: Executive Brief AND Background Threads flow naturally onto Page 1
                self.assertIn("核心判断", p1_text)
                self.assertIn("研究背景与脉络", p1_text)
                self.assertIn("RQ1", full_text)
                self.assertIn("RQ2", full_text)
                # Special Typst characters preserved literally
                for token in ("#tag", "$x$", "@ref", "*bold*", "_it_", "<ok>", "\\slash", "[br]"):
                    self.assertIn(token, full_text)
                # CJK + math/statistical symbols preserved
                for sym in ("η² = 0.24", "10⁻³", "±100 μV", "α ≤ 0.01", "r ≥ 0.45", "3 × 40"):
                    self.assertIn(sym, full_text)
                # Fallback note rendered for uninspected Table 2
                self.assertIn("原图未嵌入", full_text)

            # 2. Review paper (3-tier attribution + tag deduplication)
            rev_pdf = _make_sample_academic_pdf(root / "review.pdf", review=True)
            out_rev, warn_rev = compile_ir_to_pdf(
                _sample_review_ir(),
                output_pdf=root / "guides" / "review-guide.pdf",
                pdf_path=rev_pdf,
            )
            self.assertEqual(warn_rev, [], f"Unexpected warnings: {warn_rev}")
            with pymupdf.open(str(out_rev)) as doc:
                self.assertGreaterEqual(len(doc), 2)
                full_text = "\n".join(page.get_text() for page in doc)
                self.assertIn("综述主线与学派分歧", full_text)
                self.assertIn("(a) 原研究结果", full_text)
                self.assertIn("(b) 综述作者观点·未核原文", full_text)
                self.assertIn("(c) 领域共识", full_text)
                # Axis 3 has review_attribution='a' + distinct epistemic_tag='[相关性]' -> both kept
                self.assertIn("[相关性]", full_text)
                # Overlapping tags on Axis 1 ('b' + '[综述作者观点·未核原文]') and Axis 2 ('c' + '[领域共识]')
                # appear only in executive_brief (1 time each), NOT duplicated in review_axes!
                self.assertEqual(full_text.count("[综述作者观点·未核原文]"), 1)
                self.assertEqual(full_text.count("[领域共识]"), 1)

    def test_cli_validate_and_compile(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            ir_file = root / "guide-ir.json"
            ir_file.write_text(
                json.dumps(_sample_review_ir(), ensure_ascii=False), encoding="utf-8"
            )
            rc = cli_main(["validate", str(ir_file), "--n-pages", "3"])
            self.assertEqual(rc, 0)

            bad_file = root / "bad.json"
            bad_file.write_text('{"schema": "wrong"}', encoding="utf-8")
            rc_bad = cli_main(["validate", str(bad_file)])
            self.assertEqual(rc_bad, 2)

    def test_compile_with_null_socratic_hooks_and_null_table_cells(self):
        pymupdf = load_pymupdf()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            ir = _sample_empirical_ir(n_pages=3)
            ir["socratic_hooks"] = {
                "deep_dive_questions": None,
                "grading_rubric": None,
            }
            ir["methodology_or_framework"]["table"] = {
                "headers": ["Metric", "Value"],
                "rows": [["x", None], ["y", 42]],
            }
            ir["deep_dive"][0]["blocks"].append(
                {
                    "title": "空表边界测试",
                    "content": "验证 headers 和 rows 为 null 时不会导致 Typst 崩溃。",
                    "table": {"headers": None, "rows": None},
                }
            )
            out_pdf, warnings = compile_ir_to_pdf(
                ir,
                output_pdf=root / "guides" / "null-edge.pdf",
                pdf_path=None,
            )
            self.assertEqual(warnings, [], f"Unexpected Typst warnings: {warnings}")
            self.assertTrue(out_pdf.is_file())
            with pymupdf.open(str(out_pdf)) as doc:
                full_text = "\n".join(page.get_text() for page in doc)
                self.assertIn("Metric", full_text)
                self.assertIn("—", full_text)
                self.assertIn("42", full_text)

    def test_cli_missing_file_returns_nonzero_without_traceback(self):
        with TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "does-not-exist.json")
            missing_pdf = str(Path(tmp) / "does-not-exist.pdf")

            for argv in (
                ["validate", missing],
                ["compile", missing],
                ["prepare", missing_pdf, "--out", tmp],
            ):
                stderr_buf = io.StringIO()
                with redirect_stderr(stderr_buf):
                    rc = cli_main(argv)
                self.assertNotEqual(rc, 0, f"Expected non-zero exit code for {argv}")
                err_out = stderr_buf.getvalue()
                self.assertIn("ERROR:", err_out)
                self.assertNotIn("Traceback", err_out)


class TestWebSkillAndPromptSync(unittest.TestCase):
    REPO_ROOT = Path(__file__).resolve().parent
    WEB_SKILL_DIR = REPO_ROOT / "web-skill"
    WEB_SKILL_PATH = WEB_SKILL_DIR / "SKILL.md"
    WEB_PROMPT_PATH = REPO_ROOT / "prompts" / "layer2_web_prompt.md"

    def test_web_skill_exists_with_valid_frontmatter_and_zero_scripts(self):
        self.assertTrue(self.WEB_SKILL_PATH.is_file(), "web-skill/SKILL.md must exist")
        self.assertFalse(
            (self.WEB_SKILL_DIR / "scripts").exists(),
            "web-skill/ must not contain a scripts/ directory",
        )

        text = self.WEB_SKILL_PATH.read_text(encoding="utf-8")
        fm_match = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
        self.assertIsNotNone(fm_match, "web-skill/SKILL.md must start with YAML frontmatter")
        frontmatter = fm_match.group(1)
        self.assertRegex(frontmatter, r"(?m)^name:\s*easy-paper\s*$")
        desc_match = re.search(r"(?m)^description:\s*(.+)$", frontmatter)
        self.assertIsNotNone(desc_match, "Frontmatter must include a non-empty description")
        self.assertGreater(len(desc_match.group(1).strip()), 20)

        forbidden_patterns = (
            r"easy-paper\s+prepare",
            r"\bpython3?\b",
            r"\bpip\s+install\b",
            r"```(?:bash|sh|shell)\b",
            r"\.\./prompts/",
            r"prompts/layer2_web_prompt\.md",
            r"easy_paper/",
            r"pdf2md\.py",
            r"save_guide\.py",
        )
        for pat in forbidden_patterns:
            self.assertIsNone(
                re.search(pat, text, flags=re.IGNORECASE),
                f"web-skill/SKILL.md must not contain forbidden pattern: {pat}",
            )

        for required_token in (
            SCHEMA_VERSION,
            "handoff/",
            "body.md",
            "meta.json",
            "figures.json",
            "page-*.png",
            "PDF",
            "socratic-tutor",
            "deep_dive_questions",
            "grading_rubric",
        ):
            self.assertIn(required_token, text, f"web-skill/SKILL.md missing {required_token!r}")

    def test_web_skill_and_layer2_prompt_stay_schema_consistent_and_compile(self):
        required_top_keys = (
            "schema",
            "paper",
            "extraction_warnings",
            "executive_brief",
            "background_threads",
            "research_questions",
            "review_axes",
            "methodology_or_framework",
            "deep_dive",
            "figures",
            "writing_exercises",
            "socratic_hooks",
        )
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for idx, path in enumerate((self.WEB_SKILL_PATH, self.WEB_PROMPT_PATH)):
                text = path.read_text(encoding="utf-8")
                self.assertIn(SCHEMA_VERSION, text, f"{path.name} missing {SCHEMA_VERSION}")
                self.assertIn("socratic-tutor", text, f"{path.name} missing socratic-tutor section")
                for key in required_top_keys:
                    self.assertIn(f'"{key}"', text, f"{path.name} missing top-level key {key!r}")
                for ptype in PAPER_TYPES:
                    self.assertIn(ptype, text, f"{path.name} missing paper_type {ptype!r}")
                for tag in EPISTEMIC_TAGS:
                    self.assertIn(tag, text, f"{path.name} missing epistemic tag {tag!r}")
                for move in WRITING_MOVE_TYPES:
                    self.assertIn(move, text, f"{path.name} missing writing move {move!r}")
                for label in REVIEW_ATTRIBUTIONS.values():
                    self.assertIn(label, text, f"{path.name} missing review attribution {label!r}")

                # Embedded JSON template must extract, validate, and compile to PDF with 0 warnings
                parsed = extract_ir_json(text)
                validated = validate_ir(parsed)
                self.assertEqual(validated["schema"], SCHEMA_VERSION)
                out_pdf, warnings = compile_ir_to_pdf(
                    validated,
                    output_pdf=root / f"example-{idx}.pdf",
                    pdf_path=None,
                )
                self.assertEqual(warnings, [], f"{path.name} compiled with warnings: {warnings}")
                self.assertTrue(out_pdf.is_file())


class TestRaggedTableAndPackaging(unittest.TestCase):
    def test_short_table_row_is_padded_and_compiles_cleanly(self):
        ir = _sample_empirical_ir()
        ir["methodology_or_framework"]["table"] = {
            "headers": ["成分", "指标", "统计量", "边界"],
            "rows": [
                ["NoGo-P300", "前额叶波幅"],  # short row -> padded with two em-dashes
                ["NoGo-N2", "交互项", None, "未检出差异"],
            ],
        }
        validated = validate_ir(ir)
        rows = validated["methodology_or_framework"]["table"]["rows"]
        self.assertEqual(rows[0], ["NoGo-P300", "前额叶波幅", "—", "—"])
        self.assertEqual(rows[1], ["NoGo-N2", "交互项", "—", "未检出差异"])

        with TemporaryDirectory() as tmp:
            out_pdf, warnings = compile_ir_to_pdf(
                validated,
                output_pdf=Path(tmp) / "ragged-padded.pdf",
                pdf_path=None,
            )
            self.assertEqual(warnings, [])
            self.assertTrue(out_pdf.is_file())

    def test_overlong_table_row_rejected_by_validator(self):
        ir = _sample_empirical_ir()
        ir["methodology_or_framework"]["table"] = {
            "headers": ["Col A", "Col B"],
            "rows": [["v1", "v2", "extra_col"]],
        }
        with self.assertRaises(IRValidationError) as ctx:
            validate_ir(ir)
        self.assertIn("exceeding 2 headers", str(ctx.exception))

    def test_packaged_layer2_prompt_loads_and_matches_root_prompt(self):
        root_prompt = (
            Path(__file__).resolve().parent / "prompts" / "layer2_web_prompt.md"
        ).read_text(encoding="utf-8")
        pkg_prompt = (
            Path(__file__).resolve().parent / "easy_paper" / "prompts" / "layer2_web_prompt.md"
        ).read_text(encoding="utf-8")
        loaded = load_prompt_template()
        self.assertEqual(pkg_prompt, root_prompt)
        self.assertEqual(loaded, pkg_prompt)
        self.assertIn(SCHEMA_VERSION, loaded)


class TestScannedOcrVisionFallback(unittest.TestCase):
    def test_select_key_pages_always_includes_all_ocr_pages(self):
        meta = {
            "n_pages": 20,
            "pages_needing_ocr": [2, 5, 14, 19],
            "pages_with_tables": [3, 4],
        }
        figures = [{"id": f"Fig. {i}", "page": i} for i in range(1, 16)]
        selected = select_key_pages(figures=figures, meta=meta, max_pages=6)
        # All 4 OCR pages must be present even with tight max_pages=6
        for p in (2, 5, 14, 19):
            self.assertIn(p, selected)
        self.assertEqual(len(selected), 6)

    def test_prepare_auto_renders_ocr_pages_into_handoff_and_prompt(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = _make_sample_academic_pdf(root / "scanned.pdf")

            fake_extractor = SimpleNamespace(
                classify_pdf=lambda _: SimpleNamespace(
                    page_count=3,
                    pdf_type="scanned",
                    confidence=0.95,
                    pages_needing_ocr=[1, 3],
                ),
                extract_pages_markdown=lambda _: SimpleNamespace(
                    pages=[
                        SimpleNamespace(markdown=""),
                        SimpleNamespace(markdown="Page 2 text only"),
                        SimpleNamespace(markdown=""),
                    ],
                    pages_with_columns=[],
                    pages_with_tables=[],
                ),
            )
            with patch.object(pdf2md, "load_extractor", return_value=fake_extractor):
                extracted_dir = prepare_paper(pdf, out_root=root / "extracted", dpi=100)

            handoff = extracted_dir / "handoff"
            self.assertTrue((handoff / "page-001.png").is_file())
            self.assertTrue((handoff / "page-003.png").is_file())
            prompt_text = (handoff / "PROMPT.md").read_text(encoding="utf-8")
            self.assertIn("pages_needing_ocr", prompt_text)
            self.assertIn("PDF p. 1, 3", prompt_text)

    def test_build_prefilled_prompt_omits_ocr_note_when_no_ocr_pages(self):
        prompt = build_prefilled_prompt(
            meta={"n_pages": 3, "pdf_kind": "text_based", "pages_needing_ocr": [], "warnings": []},
            figures=[],
            rendered_pages=[Path("page-001.png")],
        )
        self.assertNotIn("pages_needing_ocr", prompt)


class TestFetchRemoteSources(unittest.TestCase):
    def test_arxiv_and_url_normalization(self):
        self.assertTrue(is_remote_source("2401.12345"))
        self.assertTrue(is_remote_source("arXiv:2401.12345v2"))
        self.assertTrue(is_remote_source("https://arxiv.org/abs/2401.12345"))
        self.assertTrue(is_remote_source("https://example.org/papers/demo.pdf"))
        self.assertFalse(is_remote_source("local/paper.pdf"))

        self.assertEqual(
            normalize_source_url("2401.12345"),
            ("https://arxiv.org/pdf/2401.12345.pdf", "arxiv-2401.12345.pdf"),
        )
        self.assertEqual(
            normalize_source_url("arXiv:2401.12345v2"),
            ("https://arxiv.org/pdf/2401.12345v2.pdf", "arxiv-2401.12345v2.pdf"),
        )
        self.assertEqual(
            normalize_source_url("https://arxiv.org/abs/2401.12345"),
            ("https://arxiv.org/pdf/2401.12345.pdf", "arxiv-2401.12345.pdf"),
        )
        self.assertEqual(
            normalize_source_url("https://arxiv.org/abs/2401.12345?context=cs"),
            ("https://arxiv.org/pdf/2401.12345.pdf", "arxiv-2401.12345.pdf"),
        )
        self.assertEqual(
            normalize_source_url("https://arxiv.org/abs/2401.12345#top"),
            ("https://arxiv.org/pdf/2401.12345.pdf", "arxiv-2401.12345.pdf"),
        )
        self.assertEqual(
            normalize_source_url("https://arxiv.org/pdf/2401.12345.pdf?download=1#page=2"),
            ("https://arxiv.org/pdf/2401.12345.pdf", "arxiv-2401.12345.pdf"),
        )
        self.assertEqual(
            normalize_source_url("https://arxiv.org/html/2401.12345v1/?ref=home#S1"),
            ("https://arxiv.org/pdf/2401.12345v1.pdf", "arxiv-2401.12345v1.pdf"),
        )
        self.assertEqual(
            normalize_source_url("https://arxiv.org/pdf/2401.12345.pdf"),
            ("https://arxiv.org/pdf/2401.12345.pdf", "arxiv-2401.12345.pdf"),
        )
        self.assertEqual(
            normalize_source_url("https://example.org/files/my-study.pdf"),
            ("https://example.org/files/my-study.pdf", "my-study.pdf"),
        )
        with self.assertRaises(FetchError):
            normalize_source_url("ftp://example.org/paper.pdf")

    def test_download_pdf_validates_magic_bytes_and_rejects_html(self):
        class _FakeResp:
            def __init__(self, payload: bytes):
                self._buf = io.BytesIO(payload)

            def read(self, n: int = -1) -> bytes:
                return self._buf.read(n)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch(
                "easy_paper.fetch._URL_OPENER.open",
                return_value=_FakeResp(b"%PDF-1.7\n%mock pdf bytes\n"),
            ) as mock_open:
                saved = download_pdf("2401.12345", dest_dir=root)
                self.assertTrue(saved.is_file())
                self.assertEqual(saved.name, "arxiv-2401.12345.pdf")
                self.assertTrue(saved.read_bytes().startswith(b"%PDF-"))
                req = mock_open.call_args[0][0]
                self.assertEqual(req.full_url, "https://arxiv.org/pdf/2401.12345.pdf")
                self.assertIn("easy-paper", req.get_header("User-agent"))

            with (
                patch(
                    "easy_paper.fetch._URL_OPENER.open",
                    return_value=_FakeResp(b"<html><body>Not Found</body></html>"),
                ),
                self.assertRaises(FetchError) as ctx,
            ):
                download_pdf("https://example.org/not-a-pdf.pdf", dest_dir=root)
            self.assertIn("%PDF-", str(ctx.exception))

    def test_redirect_handler_rejects_non_http_schemes(self):
        import http.server
        import threading
        import urllib.request

        from easy_paper.fetch import _StrictHTTPRedirectHandler

        handler = _StrictHTTPRedirectHandler()
        req = urllib.request.Request("https://example.org/start.pdf")

        # Direct handler validation raises ValueError for non-http(s) targets
        for bad_target in (
            "ftp://example.org/paper.pdf",
            "file:///etc/passwd",
            "gopher://example.org/1",
        ):
            with self.assertRaises(ValueError):
                handler.redirect_request(req, None, 302, "Found", {}, bad_target)
            with self.assertRaises(ValueError):
                handler.http_error_302(req, io.BytesIO(), 302, "Found", {"location": bad_target})
            with self.assertRaises(ValueError):
                handler.http_error_301(
                    req, io.BytesIO(), 301, "Moved Permanently", {"location": bad_target}
                )

        # HTTP(S) target is allowed by redirect_request
        ok_req = handler.redirect_request(
            req, None, 302, "Found", {}, "https://cdn.example.org/paper.pdf"
        )
        self.assertEqual(ok_req.full_url, "https://cdn.example.org/paper.pdf")

        # End-to-end via local HTTP server redirecting to ftp://, file://, and relative /real.pdf
        class _RedirectServerHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/to-ftp":
                    self.send_response(302)
                    self.send_header("Location", "ftp://example.org/paper.pdf")
                    self.end_headers()
                elif self.path == "/to-file":
                    self.send_response(301)
                    self.send_header("Location", "file:///etc/passwd")
                    self.end_headers()
                elif self.path == "/to-pdf":
                    self.send_response(302)
                    self.send_header("Location", "/real.pdf")
                    self.end_headers()
                elif self.path == "/real.pdf":
                    payload = b"%PDF-1.7\n%redirected pdf\n"
                    self.send_response(200)
                    self.send_header("Content-Type", "application/pdf")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                else:
                    self.send_response(404)
                    self.end_headers()

            def log_message(self, format, *args):
                return

        server = http.server.HTTPServer(("127.0.0.1", 0), _RedirectServerHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                for bad_path in ("/to-ftp", "/to-file"):
                    with self.assertRaises(FetchError) as ctx:
                        download_pdf(f"http://127.0.0.1:{port}{bad_path}", dest_dir=root)
                    self.assertIsInstance(ctx.exception.__cause__, ValueError)
                    self.assertIn("not allowed", str(ctx.exception))

                # Relative HTTP redirect still succeeds cleanly
                saved = download_pdf(f"http://127.0.0.1:{port}/to-pdf", dest_dir=root)
                self.assertTrue(saved.is_file())
                self.assertTrue(saved.read_bytes().startswith(b"%PDF-"))
        finally:
            server.shutdown()
            server.server_close()


class TestBatchCLI(unittest.TestCase):
    def test_batch_in_process_multi_pdf_and_error_isolation(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf_dir = root / "papers"
            sub_dir = pdf_dir / "nested"
            sub_dir.mkdir(parents=True)

            _make_sample_academic_pdf(pdf_dir / "good-empirical.pdf", review=False)
            _make_sample_academic_pdf(sub_dir / "good-review.pdf", review=True)
            (pdf_dir / "corrupt.pdf").write_bytes(b"not a valid pdf")

            summary_path = root / "summary.json"
            out_dir = root / "extracted"

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                rc = cli_main(
                    [
                        "batch",
                        str(pdf_dir),
                        "--out",
                        str(out_dir),
                        "--dpi",
                        "100",
                        "--recursive",
                        "--json-summary",
                        str(summary_path),
                    ]
                )

            # 1 corrupt PDF failed, 2 valid PDFs succeeded -> non-zero exit code with isolation
            self.assertEqual(rc, 1)
            self.assertIn("2/3 succeeded", stdout_buf.getvalue())
            self.assertTrue(summary_path.is_file())
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual(summary["total"], 3)
            self.assertEqual(summary["succeeded"], 2)
            self.assertEqual(summary["failed"], 1)
            by_name = {r["name"]: r for r in summary["results"]}
            self.assertEqual(by_name["good-empirical.pdf"]["status"], "ok")
            self.assertEqual(by_name["good-review.pdf"]["status"], "ok")
            self.assertEqual(by_name["corrupt.pdf"]["status"], "error")
            self.assertTrue(
                (
                    Path(by_name["good-empirical.pdf"]["extracted_dir"]) / "handoff" / "PROMPT.md"
                ).is_file()
            )

            # Non-recursive run on nested/ only (all valid) returns 0
            clean_summary = batch_prepare(sub_dir, out_root=out_dir, dpi=100, recursive=False)
            self.assertEqual(clean_summary["total"], 1)
            self.assertEqual(clean_summary["succeeded"], 1)
            self.assertEqual(clean_summary["failed"], 0)
            self.assertEqual(clean_summary["theme"], DEFAULT_THEME)


class TestEditorialThemes(unittest.TestCase):
    def test_resolve_theme_normalization_and_validation(self):
        self.assertEqual(DEFAULT_THEME, "monograph")
        self.assertEqual(THEMES, ("monograph", "swiss", "folio"))
        self.assertEqual(resolve_theme(None), "monograph")
        self.assertEqual(resolve_theme("monograph"), "monograph")
        self.assertEqual(resolve_theme("SWISS"), "swiss")
        self.assertEqual(resolve_theme("  Folio "), "folio")
        with self.assertRaises(ValueError) as ctx:
            resolve_theme("brutalist")
        msg = str(ctx.exception)
        self.assertIn("brutalist", msg)
        for name in THEMES:
            self.assertIn(name, msg)

    def test_all_three_themes_compile_empirical_and_review_with_edge_cases(self):
        pymupdf = load_pymupdf()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            emp_pdf = _make_sample_academic_pdf(root / "empirical.pdf", review=False)
            rev_pdf = _make_sample_academic_pdf(root / "review.pdf", review=True)

            # Enrich empirical fixture with long key_numbers & statistical operators
            emp_ir = _sample_empirical_ir(n_pages=3)
            emp_ir["executive_brief"]["key_numbers"] = [
                "最终分析 N = 46 (HC 20 / AVH 16 / NH 10)",
                "74 导 EEG，250 Hz，0.3–40 Hz，5000 次置换",
                "7 类微状态：学习集 GEV 82%，测试集 65%",
                "幻听评分 AVH 5.38 vs NH 1.00 (p < .001)",
            ]
            # Add a very wide figure alongside standard Fig. 1 to test folio stacked fallback
            emp_ir["figures"].append(
                {
                    "id": "Fig. 2",
                    "title": "宽幅时间序列条带（测试宽图自动回落堆叠布局）",
                    "page": 2,
                    "inspected": True,
                    "bbox": [0.08, 0.14, 0.92, 0.22],
                    "what_to_look_at": "核对宽幅条带在 folio 主题下自动回落为上下堆叠布局且保持清晰。",
                }
            )

            # Enrich review fixture with warnings, long key_numbers, and multiple axes
            rev_ir = _sample_review_ir(n_pages=3)
            rev_ir["extraction_warnings"] = [
                "原 PDF 第 2 页公式存在符号断裂，已结合页面 PNG 核对。"
            ]
            rev_ir["executive_brief"]["key_numbers"] = [
                "纳入 28 篇英文实证研究 (2015–2023)",
                "单次微状态准稳态窗口约 60–100 ms",
                "经典 A–D 模板解释总地形图方差 > 70%",
                "常见显著性/校正阈值 p < .05 / 10⁻³",
            ]

            for theme in THEMES:
                out_emp, warn_emp = compile_ir_to_pdf(
                    emp_ir,
                    output_pdf=root / f"emp-{theme}.pdf",
                    pdf_path=emp_pdf,
                    theme=theme,
                )
                self.assertEqual(warn_emp, [], f"{theme} empirical warnings: {warn_emp}")
                self.assertTrue(out_emp.is_file())
                with pymupdf.open(str(out_emp)) as doc:
                    self.assertGreaterEqual(len(doc), 2)
                    full_text = "\n".join(page.get_text() for page in doc)
                    self.assertIn("核心判断", full_text)
                    self.assertIn("p < .001", full_text)
                    self.assertIn("65%", full_text)
                    self.assertIn("RQ1", full_text)
                    self.assertIn("Fig. 1", full_text)
                    self.assertIn("Fig. 2", full_text)

                out_rev, warn_rev = compile_ir_to_pdf(
                    rev_ir,
                    output_pdf=root / f"rev-{theme}.pdf",
                    pdf_path=rev_pdf,
                    theme=theme,
                )
                self.assertEqual(warn_rev, [], f"{theme} review warnings: {warn_rev}")
                self.assertTrue(out_rev.is_file())
                with pymupdf.open(str(out_rev)) as doc:
                    self.assertGreaterEqual(len(doc), 2)
                    full_text = "\n".join(page.get_text() for page in doc)
                    self.assertIn("综述主线与学派分歧", full_text)
                    self.assertIn("> 70%", full_text)
                    self.assertIn("提取与核验预警", full_text)
                    # Tag deduplication preserved across all 3 themes
                    self.assertEqual(full_text.count("[综述作者观点·未核原文]"), 1)
                    self.assertEqual(full_text.count("[领域共识]"), 1)

    def test_cli_theme_parsing_defaults_and_invalid_theme_errors(self):
        parser = build_parser()
        for subcmd_argv in (
            ["compile", "dummy.json"],
            ["batch", "./papers"],
            ["prepare", "paper.pdf"],
        ):
            parsed = parser.parse_args(subcmd_argv)
            self.assertEqual(parsed.theme, DEFAULT_THEME)

        for theme in THEMES:
            parsed_comp = parser.parse_args(["compile", "dummy.json", "--theme", theme])
            self.assertEqual(parsed_comp.theme, theme)
            parsed_batch = parser.parse_args(["batch", "./papers", "--theme", theme])
            self.assertEqual(parsed_batch.theme, theme)

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            ir_file = root / "legacy-v6.json"
            # Legacy guide-ir/v6 JSON with NO theme field at all
            legacy_ir = _sample_review_ir(n_pages=3)
            self.assertNotIn("theme", legacy_ir)
            ir_file.write_text(json.dumps(legacy_ir, ensure_ascii=False), encoding="utf-8")

            # Backwards-compatible default compile + explicit --theme override
            out_default = root / "out-default.pdf"
            out_swiss = root / "out-swiss.pdf"
            out_folio = root / "out-folio.pdf"

            for argv, expected_pdf in (
                (["compile", str(ir_file), "--out", str(out_default)], out_default),
                (["compile", str(ir_file), "--theme", "swiss", "--out", str(out_swiss)], out_swiss),
                (["compile", str(ir_file), "--theme", "folio", "--out", str(out_folio)], out_folio),
            ):
                stdout_buf = io.StringIO()
                stderr_buf = io.StringIO()
                with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                    rc = cli_main(argv)
                self.assertEqual(rc, 0, f"{argv} failed: {stderr_buf.getvalue()}")
                self.assertTrue(expected_pdf.is_file())

            # Invalid --theme returns exit code 2 with helpful ERROR message and no traceback
            for bad_argv in (
                ["compile", str(ir_file), "--theme", "unknown-theme"],
                ["batch", str(root), "--theme", "unknown-theme"],
                ["prepare", str(root / "missing.pdf"), "--theme", "unknown-theme"],
            ):
                stderr_buf = io.StringIO()
                with redirect_stderr(stderr_buf):
                    rc = cli_main(bad_argv)
                self.assertEqual(rc, 2)
                err = stderr_buf.getvalue()
                self.assertIn("ERROR:", err)
                self.assertIn("unknown-theme", err)
                self.assertIn("monograph", err)
                self.assertNotIn("Traceback", err)

            # Batch CLI propagates --theme into summary.json and README_HANDOFF.txt
            pdf_dir = root / "batch-pdfs"
            pdf_dir.mkdir()
            _make_sample_academic_pdf(pdf_dir / "sample.pdf", review=False)
            summary_path = root / "batch-summary.json"
            out_extracted = root / "extracted"
            stdout_buf = io.StringIO()
            with redirect_stdout(stdout_buf):
                rc = cli_main(
                    [
                        "batch",
                        str(pdf_dir),
                        "--out",
                        str(out_extracted),
                        "--dpi",
                        "100",
                        "--theme",
                        "folio",
                        "--json-summary",
                        str(summary_path),
                    ]
                )
            self.assertEqual(rc, 0)
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual(summary["theme"], "folio")
            handoff_readme = (
                Path(summary["results"][0]["extracted_dir"]) / "handoff" / "README_HANDOFF.txt"
            ).read_text(encoding="utf-8")
            self.assertIn("--theme folio", handoff_readme)


if __name__ == "__main__":
    unittest.main()
