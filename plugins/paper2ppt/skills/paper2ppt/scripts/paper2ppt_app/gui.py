"""A small cross-platform desktop form using Python's bundled Tkinter."""
from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .config import DISCUSSION_HELP, SharingConfig, recommended_slides

LANGUAGES = {"中文": "zh", "English": "en"}
DISCUSSIONS = {"关闭开放环节": "none", "Q&A 提问": "qa", "讨论问题": "questions", "下一步工作": "next_steps"}
TYPES = {"自动判断": "auto", "基准或评测": "benchmark", "方法": "method", "数据集": "dataset", "系统": "system", "理论": "theory", "调研": "survey", "应用": "application"}
REFERENCES = {"视觉和叙事": "both", "仅视觉": "visual", "仅叙事": "narrative", "不使用": "none"}


class App:
    def __init__(self, root):
        self.root = root
        root.title("Paper2PPT · 论文分享")
        root.geometry("960x920")
        self.events = queue.Queue()
        self.supplements = []
        self.values = {}
        self.busy = False
        self.last_output = None
        canvas = tk.Canvas(root, highlightthickness=0)
        scrollbar = ttk.Scrollbar(root, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        self.form = ttk.Frame(canvas, padding=22)
        self.window = canvas.create_window((0, 0), window=self.form, anchor="nw")
        self.form.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(self.window, width=event.width))
        self.form.columnconfigure(1, weight=1)
        self.row = 0
        self.label("从研究问题到关键发现", heading=True)
        self.label("选择论文，确认分享需求。讲稿默认写入 PPT 备注。不会复用上次任务的内容。")
        self.entry("source", "论文 PDF 或链接", button="选择 PDF", callback=self.pick_source)
        self.entry("reference", "参考 PPT / PDF / 截图（可选）", button="选择参考", callback=self.pick_reference)
        self.combo("reference_mode", "参考方式", REFERENCES)
        self.supplement_label = ttk.Label(self.form, text="尚未选择补充材料")
        self.supplement_label.grid(row=self.row, column=1, sticky="w")
        ttk.Button(self.form, text="选择补充 PDF（可选）", command=self.pick_supplements).grid(row=self.row, column=0, sticky="w", pady=5)
        self.row += 1
        self.combo("slide_language", "页面语言", LANGUAGES)
        self.combo("notes_language", "讲稿语言", LANGUAGES)
        self.entry("audience", "听众", "跨方向研究生")
        self.entry("setting", "分享场景", "课题组论文分享")
        self.entry("goal", "希望听众理解什么", "理解研究问题、核心证据和适用边界")
        self.entry("duration_minutes", "讲述时长（分钟）", "20")
        self.entry("slide_cap", "总页数上限（含封面、结尾、附录）", "12")
        self.recommendation = ttk.Label(self.form, wraplength=800)
        self.recommendation.grid(row=self.row, column=0, columnspan=3, sticky="w", pady=5)
        self.row += 1
        for key in ("duration_minutes", "slide_cap"):
            self.values[key].trace_add("write", self.update_recommendation)
        self.update_recommendation()
        self.combo("paper_type", "论文类型", TYPES)
        self.combo("discussion", "开放环节", DISCUSSIONS)
        self.label(DISCUSSION_HELP)
        self.check("resource_links", "展示论文、代码和数据集链接（仅使用原文中可核验的链接）")
        self.check("appendix", "保留附录（仍计入总页数上限）")
        self.check("separate_notes", "另外导出 Markdown 讲稿")
        self.entry("output", "输出位置", str(Path.cwd() / "output"), button="选择目录", callback=self.pick_output)
        self.label("自动生成需要你自己的模型接口，也可以只准备原文供其他 Agent 使用。", heading=True)
        self.entry("base_url", "兼容接口地址", os.getenv("PAPER2PPT_BASE_URL", ""))
        self.entry("model", "模型名称", os.getenv("PAPER2PPT_MODEL", ""))
        self.entry("api_key", "API 密钥（仅本次内存使用）", os.getenv("PAPER2PPT_API_KEY", ""), secret=True)
        self.check("reference_vision", "向支持图片的模型发送参考截图（未勾选时不声称完成视觉模仿）")
        self.check("consent", "允许将所选论文和补充材料文本发送给上述模型服务，可能产生该服务的费用")
        actions = ttk.Frame(self.form)
        actions.grid(row=self.row, column=0, columnspan=3, sticky="w", pady=12)
        ttk.Button(actions, text="生成 PPT", command=lambda: self.start("generate")).pack(side="left", padx=4)
        ttk.Button(actions, text="准备给其他 Agent", command=lambda: self.start("prepare")).pack(side="left", padx=4)
        ttk.Button(actions, text="导入页面计划并生成", command=self.import_plan).pack(side="left", padx=4)
        self.row += 1
        self.status = tk.StringVar(value="就绪。首次使用需已安装 requirements.txt 中的依赖。")
        ttk.Label(self.form, textvariable=self.status, wraplength=830).grid(row=self.row, column=0, columnspan=3, sticky="w")
        self.row += 1
        self.log = tk.Text(self.form, height=7, wrap="word")
        self.log.grid(row=self.row, column=0, columnspan=3, sticky="ew", pady=8)
        root.after(120, self.poll)

    def label(self, text, heading=False):
        ttk.Label(self.form, text=text, wraplength=820, font=("Microsoft YaHei", 13 if heading else 10)).grid(row=self.row, column=0, columnspan=3, sticky="w", pady=(8, 5))
        self.row += 1

    def entry(self, name, label, default="", button=None, callback=None, secret=False):
        ttk.Label(self.form, text=label).grid(row=self.row, column=0, sticky="w", pady=5, padx=(0, 12))
        variable = tk.StringVar(value=default)
        self.values[name] = variable
        ttk.Entry(self.form, textvariable=variable, show="*" if secret else "").grid(row=self.row, column=1, sticky="ew")
        if button:
            ttk.Button(self.form, text=button, command=callback).grid(row=self.row, column=2, padx=(8, 0))
        self.row += 1

    def combo(self, name, label, mapping):
        ttk.Label(self.form, text=label).grid(row=self.row, column=0, sticky="w", pady=5)
        variable = tk.StringVar(value=next(iter(mapping)))
        self.values[name] = variable
        ttk.Combobox(self.form, textvariable=variable, values=list(mapping), state="readonly").grid(row=self.row, column=1, sticky="ew")
        self.row += 1

    def check(self, name, text):
        self.values[name] = tk.BooleanVar(value=False)
        ttk.Checkbutton(self.form, text=text, variable=self.values[name]).grid(row=self.row, column=0, columnspan=3, sticky="w", pady=3)
        self.row += 1

    def pick_source(self):
        path = filedialog.askopenfilename(filetypes=[("论文 PDF", "*.pdf")])
        if path:
            self.values["source"].set(path)

    def pick_reference(self):
        path = filedialog.askopenfilename(filetypes=[("参考演示", "*.pdf *.pptx *.png *.jpg *.jpeg *.webp")])
        if path:
            self.values["reference"].set(path)

    def pick_supplements(self):
        self.supplements = list(filedialog.askopenfilenames(filetypes=[("补充 PDF", "*.pdf")]))
        self.supplement_label.configure(text=f"已选 {len(self.supplements)} 个补充文件")

    def pick_output(self):
        path = filedialog.askdirectory()
        if path:
            self.values["output"].set(path)

    def update_recommendation(self, *_):
        try:
            minutes, cap = float(self.values["duration_minutes"].get()), int(self.values["slide_cap"].get())
            if not 1 <= minutes <= 180:
                raise ValueError()
            low, high = recommended_slides(minutes)
            text = f"建议 {low}–{high} 页。"
            if high > cap:
                text += f"当前上限为 {cap} 页，可提高上限或减少内容。"
            self.recommendation.configure(text=text)
        except (ValueError, OverflowError):
            self.recommendation.configure(text="请输入有效的讲述时长和总页数上限")

    def get_config(self):
        data = {name: self.values[name].get() for name in ("audience", "setting", "goal", "resource_links", "appendix", "separate_notes")}
        for key, mapping in (("slide_language", LANGUAGES), ("notes_language", LANGUAGES), ("discussion", DISCUSSIONS), ("paper_type", TYPES), ("reference_mode", REFERENCES)):
            data[key] = mapping[self.values[key].get()]
        data.update(duration_minutes=float(self.values["duration_minutes"].get()), slide_cap=int(self.values["slide_cap"].get()))
        config = SharingConfig(**data)
        config.validate()
        return config

    def start(self, action):
        if self.busy:
            return
        try:
            config = self.get_config()
            source = self.values["source"].get().strip()
            if not source:
                raise ValueError("请选择论文 PDF 或填写来源地址")
            client = None
            if action == "generate":
                if not self.values["consent"].get():
                    raise ValueError("自动生成前请确认所选模型的数据发送和费用说明")
                from .model import ChatClient
                client = ChatClient(self.values["base_url"].get(), self.values["model"].get(), self.values["api_key"].get())
            output = Path(self.values["output"].get()) / datetime.now().strftime("run-%Y%m%d-%H%M%S-%f")
            options = {"supplements": self.supplements.copy(), "reference": self.values["reference"].get().strip() or None}
            vision = self.values["reference_vision"].get()
        except (ValueError, KeyError) as error:
            messagebox.showerror("请检查设置", str(error))
            return
        def work():
            from .pipeline import generate, prepare
            self.last_output = output
            if action == "generate":
                generate(source, output, config, client, **options, reference_vision=vision, progress=self.events.put)
            else:
                prepare(source, output, config, **options, progress=self.events.put)
                self.events.put("请让其他 Agent 读取 .work/generation_request.json，按其中约定生成 slide_plan.json，再点击导入页面计划。")
            return str(output)
        self.run_worker(work)

    def import_plan(self):
        if self.busy:
            return
        output = self.last_output or Path(filedialog.askdirectory(title="选择此前准备的任务目录") or ".")
        if not (output / "run_config.yaml").is_file():
            messagebox.showerror("未找到任务", "请选择包含 run_config.yaml 的任务目录")
            return
        plan = filedialog.askopenfilename(title="选择 Agent 生成的页面计划", filetypes=[("页面计划 JSON", "*.json")])
        if not plan:
            return
        def work():
            from .pipeline import finalize
            finalize(output, plan_path=Path(plan), progress=self.events.put)
            return str(output)
        self.run_worker(work)

    def run_worker(self, function):
        self.busy = True
        def worker():
            try:
                self.events.put(("done", function()))
            except Exception as error:
                self.events.put(("error", str(error)))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        while not self.events.empty():
            event = self.events.get_nowait()
            if isinstance(event, tuple):
                self.busy = False
                state, message = event
                self.status.set(("完成。输出位于 " if state == "done" else "未完成。") + message)
                if state == "error":
                    messagebox.showerror("生成未完成", message)
            else:
                self.status.set(event)
                self.log.insert("end", event + "\n")
                self.log.see("end")
        self.root.after(120, self.poll)


def launch():
    root = tk.Tk()
    App(root)
    root.mainloop()
