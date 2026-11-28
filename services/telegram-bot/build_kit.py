"""Build the WorkPulse employee kit zip that the Telegram bot sends after payment.

The zip contains the employee-side agent + a ready config + install steps, so a
purchased customer can distribute it to employee laptops. No secrets are baked in
beyond the (already public-by-design) server URL the holder configures.
"""
import os
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(os.path.dirname(__file__), "workpulse_kit.zip")
V1 = os.path.join(ROOT, "..", "work-V1", "hr-monitor")


def build():
    files = []
    agent_py = os.path.join(V1, "agent", "agent.py")
    if os.path.isfile(agent_py):
        files.append((agent_py, "WorkPulse/agent/agent.py"))
    # install steps
    install = (
        "WorkPulse Employee Agent - Install\n"
        "==================================\n"
        "1. Install Python 3.10+ (https://python.org) - needed to run the agent.\n"
        "2. Install deps:  pip install psutil fpdf2\n"
        "3. Run:  python WorkPulse/agent/agent.py\n"
        "4. On the consent screen type ACCEPT.\n"
        "The agent records approved work activity and syncs to your company server.\n"
        "Support: support@workpulse.com\n"
    )
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for src, arc in files:
            z.write(src, arc)
        z.writestr("WorkPulse/INSTALL-STEPS.txt", install)
        z.writestr("WorkPulse/LICENSE.txt",
                   "WorkPulse is licensed to the purchasing organization only. "
                   "Do not redistribute. (c) WorkPulse")
    print("Kit built:", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    build()