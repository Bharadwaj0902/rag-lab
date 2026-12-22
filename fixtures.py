"""Build reproducible, explicitly synthetic course and Git examples, offline."""
import os
import subprocess
import wave
from pathlib import Path

BASE = Path(__file__).resolve().parent
DEMO = BASE / "examples"
REPO = BASE / "data" / "workshop-demo"
TITLE = "Learning from data"
NOTES = [
    ("Training and validation", "Use the training split to fit the model. Use the validation split to choose settings such as the learning rate. Keep the test split untouched until the final evaluation.", "Splitting data before fitting a scaler prevents information from leaking out of the test set."),
    ("Precision and recall", "Precision is the fraction of positive predictions that are correct. Recall is the fraction of actual positives that the model finds.", "A classifier that flags ten photos and correctly identifies eight of them has a precision of 80 percent."),
    ("Feature scaling", "Standardization subtracts the training mean from each feature and divides by the training standard deviation. Reuse those same statistics for validation and test examples.", "Scaling prevents a feature measured in thousands from dominating a distance calculation just because of its units."),
    ("Regularization", "Dropout randomly switches off some hidden units during training. It reduces reliance on individual neurons and helps control overfitting.", "During evaluation, turn dropout off so repeated predictions are stable."),
]
SPEECH = [
    ("Loss functions", "A loss function measures the error between a prediction and its target. Smaller loss means that the prediction fits the target better."),
    ("Gradient descent", "Gradient descent updates model weights by taking a step in the opposite direction of the gradient. The learning rate sets the size of each step."),
    ("Backpropagation", "Backpropagation computes gradients from the output layer back to the input layer. It applies the chain rule to calculate how each weight affects the loss."),
    ("Early stopping", "Early stopping ends training when validation loss stops improving. We save the best model and restore its weights at the end."),
]


def example_git():
    if (REPO / ".git").exists():
        return REPO
    REPO.mkdir(parents=True, exist_ok=True)
    if any(REPO.iterdir()):
        raise ValueError("The sample folder is occupied.")
    def git(*args):
        subprocess.run(["git", "-c", "user.name=Workshop Demo", "-c", "user.email=demo@example.invalid",
                        "-c", "core.autocrlf=false", *args], cwd=REPO, check=True, stdout=subprocess.DEVNULL)
    git("init", "-b", "main")
    files = {
        "README.md": "# Workshop desk\n\nStart the local development server with python -m desk. Set DESK_PORT to change the listening port. The default is 8050.\n",
        "accounts.py": 'def sign_in(username, password, provider):\n    """Handle login through the identity provider."""\n    return provider.authenticate(username, password)\n',
        "seats.py": 'def reserve_seat(roster, guest, capacity):\n    """Add one attendee to the guest list."""\n    if len(roster) >= capacity:\n        raise ValueError("Workshop full")\n    roster.append(guest)\n',
        "schedule.py": 'def overlaps(start, end, other_start, other_end):\n    """Detect a scheduling conflict between two workshop intervals."""\n    return start < other_end and other_start < end\n',
        "exports.py": 'def export_roster(rows, file):\n    """Write the attendance list to a CSV spreadsheet."""\n    import csv\n    csv.writer(file).writerows(rows)\n',
        "billing.py": 'def apply_coupon(amount, discount):\n    """Subtract a discount without letting the price become negative."""\n    return max(0, amount - discount)\n',
        "email_queue.py": 'def enqueue_receipt(queue, booking):\n    """Schedule a confirmation email after a successful reservation."""\n    queue.put(("receipt", booking))\n',
        "reports.py": 'class Attendance:\n    def check_in_rate(self, arrived, booked):\n        """Share of bookings that resulted in a visit."""\n        return arrived / booked if booked else 0\n',
        "venues.js": 'export function nearestRoom(rooms) {\n  // Sort rooms by walking distance from the entrance.\n  return [...rooms].sort((a, b) => a.distance - b.distance)[0];\n}\n',
        "desk.py": 'import os\nfrom http.server import BaseHTTPRequestHandler, HTTPServer\n\nclass Status(BaseHTTPRequestHandler):\n    def do_GET(self):\n        self.send_response(204)\n        self.end_headers()\n\nif __name__ == "__main__":\n    HTTPServer(("127.0.0.1", int(os.getenv("DESK_PORT", "8050"))), Status).serve_forever()\n',
    }
    for name, content in files.items():
        (REPO / name).write_text(content, encoding="utf8")
    git("add", ".")
    git("commit", "-m", "Create a synthetic workshop desk for search examples")
    for name, old, new, msg in [
        ("seats.py", "    if len", "    if guest in roster:\n        return\n    if len",
         "Ignore duplicate guests in reserve_seat because browser retries created duplicate bookings"),
        ("exports.py", "    csv.writer(file).writerows(rows)", "    writer = csv.writer(file)\n    writer.writerow(['Guest', 'Arrival'])\n    writer.writerows(rows)",
         "Add column headers to export_roster so volunteers can distinguish names from arrival times"),
    ]:
        (REPO / name).write_text(files[name].replace(old, new), encoding="utf8")
        git("add", name)
        git("commit", "-m", msg)
    return REPO


def pdf():
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import simpleSplit
    DEMO.mkdir(exist_ok=True)
    doc = Canvas(str(DEMO/"Study notes.pdf"), pagesize=(600, 760), invariant=1)
    doc.setTitle(TITLE)
    for i, (title, body, tip) in enumerate(NOTES, 1):
        doc.setFillColorRGB(.08, .35, .33)
        doc.setFont("Helvetica-Bold", 12)
        doc.drawString(48, 692, f"FOUNDATIONS    /    STUDY NOTES                                     {i:02}   /   04")
        doc.setFillColorRGB(.09,.14,.23)
        doc.setFont("Times-Bold", 36)
        doc.drawString(48, 595, title)
        for text, y in [(body, 535), (tip, 330)]:
            doc.setFont("Helvetica", 17)
            for line in simpleSplit(text, "Helvetica", 17, 495):
                doc.drawString(48, y, line)
                y -= 27
        doc.setFont("Helvetica-Bold", 12)
        doc.drawString(48, 367, "IN PRACTICE")
        doc.showPage()
    doc.save()


def video():
    import imageio_ffmpeg
    from PIL import Image, ImageDraw, ImageFont
    tmp = BASE / "data" / "narration"
    tmp.mkdir(parents=True, exist_ok=True)
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    for i, (heading, body) in enumerate(SPEECH):
        wav = tmp/f"{i}.wav"
        env = dict(os.environ, NARRATION=body, OUTPUT_WAV=str(wav))
        subprocess.run([r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe","-NoProfile","-NonInteractive","-Command",
                        "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Speech; "
                        "$voice=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                        "$voice.SelectVoice('Microsoft Zira Desktop'); $voice.Rate=-1; "
                        "$voice.SetOutputToWaveFile($env:OUTPUT_WAV); $voice.Speak($env:NARRATION); $voice.Dispose()"],
                       env=env, check=True)
        with wave.open(str(wav)) as audio:
            assert audio.getnframes()/audio.getframerate() < 15
        img = Image.new("RGB",(960,540),"#102f36")
        draw = ImageDraw.Draw(img)
        def label(pos,text,size,color,font="segoeui"):
            draw.text(pos,text,font=ImageFont.truetype("C:/Windows/Fonts/"+font+".ttf",size),fill=color)
        label((60,54),"NEURAL NETWORKS     /     MINI LECTURE",22,"#98e2cd","segoeuib")
        label((60,153),heading,62,"white","segoeuib")
        label((60,260),body.split(". ")[0][:62],24,"#deecec")
        if len(body.split(". ")[0])>62:
            prefix=body.split(". ")[0][:62].rsplit(" ",1)[0]
            draw.rectangle((50,251,952,350),fill="#102f36")
            label((60,260),prefix,24,"#deecec")
            label((60,298),body.split(". ")[0][len(prefix)+1:]+".",24,"#deecec")
        for j in range(4):
            draw.rounded_rectangle((60+j*212,434,258+j*212,443),4,fill="#e2e98a" if i==j else "#46686c")
        label((60,462),f"CHAPTER 0{i+1}    /    04",17,"#98e2cd")
        img.save(tmp/f"{i}.png")
        subprocess.run([ff,"-loglevel","error","-y","-loop","1","-framerate","5","-i",str(tmp/f"{i}.png"),
                        "-i",str(wav),"-af","apad","-t","15","-pix_fmt","yuv420p","-c:v","libx264","-preset","veryfast",
                        "-c:a","aac","-ar","16000",str(tmp/f"{i}.mp4")],check=True)
    (tmp/"clips.txt").write_text("".join(f"file '{i}.mp4'\n" for i in range(4)),encoding="ascii")
    subprocess.run([ff,"-y","-loglevel","error","-f","concat","-i",str(tmp/"clips.txt"),"-c","copy","-movflags","+faststart",
                    str(DEMO/"Neural networks.mp4")],check=True)


if __name__ == "__main__":
    example_git()
    pdf()
    video()
