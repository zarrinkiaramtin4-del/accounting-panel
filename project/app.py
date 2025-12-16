from flask import Flask, render_template, request
from openai import OpenAI
import json
import os
import jdatetime
import re

# =========================
# تنظیمات اولیه
# =========================
app = Flask(__name__)
client = OpenAI()   # API Key از Environment Variable خوانده می‌شود
HISTORY_FILE = "history.json"

# =========================
# ابزارهای کمکی
# =========================
def shamsi_today():
    return jdatetime.date.today().strftime("%Y/%m/%d")

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

def save_history(entry):
    history = load_history()
    history.insert(0, entry)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

def extract_json(text):
    """
    استخراج امن JSON از خروجی هوش مصنوعی
    """
    match = re.search(r'\{[\s\S]*\}', text)
    if not match:
        raise ValueError("JSON معتبر یافت نشد")
    return json.loads(match.group())

# =========================
# Prompt نهایی (فارسی + IFRS)
# =========================
SYSTEM_PROMPT = """
تو یک حسابدار ارشد حرفه‌ای مسلط به IFRS هستی.

قوانین الزامی:
1. تمام خروجی فقط به زبان فارسی باشد
2. از اصطلاحات فارسی استفاده کن:
   بدهکار، بستانکار، پیش‌پرداخت، درآمد تحقق‌نیافته،
   هزینه تعهدی، ذخیره، استهلاک، تعدیلات پایان دوره
3. از تنگلیسی و واژه‌های Debit / Credit خودداری کن
4. قبل از ثبت، تحلیل حرفه‌ای انجام بده
5. اگر فرضی می‌گیری، صریح بنویس
6. اگر قضاوت حرفه‌ای لازم است، اعلام کن
7. تراز بدهکار و بستانکار الزامی است
8. در صورت نیاز، ثبت چندمرحله‌ای را توضیح بده

خروجی فقط JSON معتبر باشد و هیچ متن اضافی نده.
"""

USER_TEMPLATE = """
شرح عملیات حسابداری:
{description}

خروجی دقیقاً با این ساختار JSON:

{{
  "operation_type": "",
  "basis": "نقدی یا تعهدی",
  "judgment_required": true/false,
  "assumptions": "",
  "ifrs_standards": [],
  "debits": [
    {{ "account": "", "amount": "" }}
  ],
  "credits": [
    {{ "account": "", "amount": "" }}
  ],
  "analysis": {{
    "timing_reasoning": "",
    "account_reasoning": "",
    "amount_reasoning": "",
    "ifrs_reasoning": ""
  }}
}}
"""

# =========================
# Routes
# =========================
@app.route("/", methods=["GET", "POST"])
def index():
    journal = None
    error = None

    if request.method == "POST":
        description = request.form.get("description", "").strip()

        if not description:
            error = "❌ شرح عملیات وارد نشده است"
        else:
            try:
                response = client.responses.create(
                    model="gpt-4.1-mini",
                    input=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": USER_TEMPLATE.format(description=description)}
                    ]
                )

                raw_text = response.output_text
                data = extract_json(raw_text)

                # افزودن تاریخ شمسی
                data["date"] = shamsi_today()

                # ذخیره در تاریخچه
                save_history(data)

                journal = data

            except Exception as e:
                print("ERROR:", e)
                error = "❌ خطا در پردازش پاسخ هوش مصنوعی"

    return render_template("index.html", journal=journal, error=error)

@app.route("/history")
def history():
    return render_template("history.html", history=load_history())

# =========================
# اجرا
# =========================
if __name__ == "__main__":
    app.run(debug=True)
