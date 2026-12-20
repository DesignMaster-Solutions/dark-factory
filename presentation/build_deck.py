# Builds presentation/dark-factory.pptx; PDF: soffice --headless --convert-to pdf --outdir presentation presentation/dark-factory.pptx
# Run: uv run --no-project --with python-pptx python3 presentation/build_deck.py presentation/logo.png
import sys
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

NAVY, CYAN, BLUE, GREY, WHITE = (RGBColor(0x00, 0x00, 0x53), RGBColor(0x00, 0xDA, 0xFF),
                                 RGBColor(0x00, 0x6D, 0xA9), RGBColor(0x55, 0x6A, 0x7A), RGBColor(0xFF, 0xFF, 0xFF))
LOGO = Path(sys.argv[1]) if len(sys.argv) > 1 else None
OUT = Path(__file__).with_name("dark-factory.pptx")

SLIDES = [
    ("Dark Factory", "A person who hands a job to coding agents and walks away cannot tell a green sample from a service that breaks the rules. "
     "Three seats plan, build and check it; the person reads the verdicts and does not steer the steps in between.",
     ["Team: Design Master Solutions LLC",
      "Repo: github.com/DesignMaster-Solutions/dark-factory (MIT)",
      "Mandates are generic: no endpoint, field or error code of the task"]),
    ("The crew", "Each seat is its own BAND participant with its own mandate file.",
     ["Planner: splits the job into ordered items, copies the job's own check into each one, hands one item to Builder",
      "Builder: implements only that item, runs the stated check, posts the output to Checker",
      "Checker: PASSED or BLOCKED, from the check output posted in the room. It never writes the product",
      "Nobody declares their own work done"]),
    ("Who talks to whom", "Delivery is scoped by @mention, so the veto cannot be skipped.",
     ["Person -> @Planner, once, with the job",
      "Planner -> @Builder with one open item and its check",
      "Builder -> @Checker with the change and the check output",
      "Checker -> @Builder on BLOCKED, @Planner on PASSED (never both)",
      "Planner -> person only after the last PASSED"]),
    ("Guardrails we added from failures we saw", "Every rule below came from a room that went wrong in rehearsal.",
     ["Planner never asks the person: an ambiguous job becomes an 'Assumed:' line, not a stall",
      "The job's check travels on the @Builder line, with every literal value it touches",
      "Checker runs the requested check independently and reports a failure to Builder",
      "Nothing closes before a Checker verdict exists in the room",
      "The final review compares the integration script with the original before accepting a run",
      "The startup check makes an offline request to the service before integration"]),
    ("Measured on a rehearsal job", "These small trials tested whether the agents could finish a job together.",
     ["5 Dec: three seats on one workspace, 7 turns, about 35 s, two PASSED cycles, 8 tests passed when re-run outside the agents",
      "6 Dec: first live BAND room closed in 48 s, Planner -> Builder -> Checker PASSED twice",
      "9 Dec: 4 fresh rooms, each on its own Docker daemon: 2 of the first 3 closed; the stall was traced "
      "and fixed, and the 4th room closed with both gates green",
      "To try your own team, follow band/SETUP.md in the repository. Run zsh band/new_run.sh --check to validate the configuration offline before opening a room."]),
    ("Official task", "Exposure, 20 Dec 2026. Watch the BAND rooms at https://youtu.be/SOt6Dv6fY_w",
     ["Run 28, one room per stage: stage 1 passed in 53 min (c5eb374, loss 56.2%), stage 2 in 1 h 51 min after three BLOCKED verdicts (3739d8c, loss 63.6%, ceiling 75%). Stage 3 did not pass.",
      "Run 10 passed the sample in 17 min but reported the wrong opening day in all three quarters. Checker now plays the quarters and rejects that result.",
      "OpenCode ran poolside/laguna-xs-2.1 for Planner and nvidia/nemotron-3.5-super-vl-120b-a12b for Builder and Checker.",
      "Cost of the two passing rooms: 1,644,644 input and 293,733 output tokens (32 events), NVIDIA API Catalog free endpoint, US$0 in model charges."]),
]


def text(slide, x, y, w, h, s, size, color, bold=False):
    tf = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    tf.word_wrap = True
    for i, line in enumerate(s if isinstance(s, list) else [s]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text, p.font.size, p.font.bold, p.font.color.rgb, p.font.name = line, Pt(size), bold, color, "Arial"
        p.space_after = Pt(8)


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
for n, (title, lead, bullets) in enumerate(SLIDES, 1):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.12))
    bar.fill.solid(); bar.fill.fore_color.rgb = CYAN; bar.line.fill.background()
    text(s, 0.7, 0.5, 12, 1, title, 40, NAVY, bold=True)
    text(s, 0.7, 1.5, 11.5, 1, lead, 20, BLUE)
    text(s, 0.9, 2.6, 11.5, 4.3, ["- " + b for b in bullets], 18, NAVY)
    text(s, 0.7, 6.9, 6, 0.4, f"Dark Factory Hackathon 2026  |  {n}/{len(SLIDES)}", 11, GREY)
    if LOGO and LOGO.exists():
        s.shapes.add_picture(str(LOGO), Inches(10.4), Inches(6.85), height=Inches(0.45))
prs.save(OUT)
print(OUT)
