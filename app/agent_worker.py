# app/agent_worker.py
import os, json, random, asyncio, re
from livekit import agents
from livekit.agents import (
    AgentSession, Agent, RoomInputOptions, RoomOutputOptions,
    AgentStateChangedEvent, UserInputTranscribedEvent
)
from livekit.plugins import openai

AGENT_NAME = os.getenv("AGENT_NAME", "kebbi-ai-agent")

RANDOM_MOTIONS = [
    "666_RE_Bye","666_TA_LookRL","666_PE_Killed","666_DA_Scratching",
    "666_IM_Rooster","666_TA_LookLR","666_PE_PlayGuitar","666_DA_PickUp"
]
HANDSHAKE_MOTION = "888_ML_RhandShake_11"

HANDSHAKE_PATTERNS = [
    r"\bصافح(ني|ني؟|ني بالله|ني لو سمحت)?\b",
    r"\bمصافح(ة|ه)\b",
    r"\bسلم\s*علي\b",
    r"\bتعال\s*صافحني\b",
    r"\bshake\s*(my\s*)?hand\b",
    r"\bhand\s*shake\b",
    r"\bhandshake\b",
    r"دەست\s*(بدە|بدە؟|لەبدە|لێبدە)",
    r"بێ\s*زەحمەت\s*دەست\s*(بدە|لێبدە)",
    r"دەتوانیت\s*دەست\s*(بدە|لێبدە)",
    r"\bdest\s*(bide|bde|bidê|lede|le\s*bide|le\s*bde)\b",
    r"\bbi\s*zahmet\s*dest\s*(bide|bde)\b",
]

def looks_like_handshake_fast(text: str) -> bool:
    t = (text or "").strip().lower()
    t = re.sub(r"[؟?!.،,]", " ", t)
    for p in HANDSHAKE_PATTERNS:
        if re.search(p, t, flags=re.IGNORECASE):
            return True
    return False

async def send_motion(ctx: agents.JobContext, motion_id: str):
    payload = json.dumps({"type": "motion", "id": motion_id}).encode("utf-8")
    await ctx.room.local_participant.publish_data(payload, reliable=True, topic="robot_cmd")

async def send_speaking(ctx: agents.JobContext, state: str):
    payload = json.dumps({"type": "assistant_speaking", "state": state}).encode("utf-8")
    await ctx.room.local_participant.publish_data(payload, reliable=True, topic="robot_cmd")

class KebbiAssistant(Agent):
    def __init__(self):
        super().__init__(
            instructions=(
                "You are a real-time robot voice assistant.\n"
                "You are a physical robot called Kebbi.\n"
                "Language rule (VERY IMPORTANT):\n"
                "- Reply in the SAME language as the user's latest message.\n"
                "- If user switches language, switch immediately.\n"
                "Behavior:\n"
                "- Keep replies short.\n"
                "- If the user asks for a handshake, confirm briefly then proceed.\n"
            )
        )

async def entrypoint(ctx: agents.JobContext):
    await ctx.connect()
    print("✅ Agent connected to room:", ctx.room.name)

    llm = openai.realtime.RealtimeModel(voice=os.getenv("OPENAI_VOICE", "alloy"))
    session = AgentSession(llm=llm)

    pending_motion = {"id": None, "force_handshake": False}

    @session.on("user_input_transcribed")
    def on_user_input(ev: UserInputTranscribedEvent):
        if not ev.is_final:
            return
        txt = (ev.transcript or "").strip()

        # قرار الحركة (handshake/random) بسرعة
        if looks_like_handshake_fast(txt):
            pending_motion["id"] = HANDSHAKE_MOTION
            pending_motion["force_handshake"] = True
        else:
            pending_motion["id"] = random.choice(RANDOM_MOTIONS)
            pending_motion["force_handshake"] = False

    @session.on("agent_state_changed")
    def on_agent_state(ev: AgentStateChangedEvent):
        st = str(ev.new_state)

        if st == "speaking":
            asyncio.create_task(send_speaking(ctx, "start"))
            mid = pending_motion["id"] or random.choice(RANDOM_MOTIONS)
            pending_motion["id"] = None
            asyncio.create_task(send_motion(ctx, mid))

        elif st in ("listening", "idle"):
            asyncio.create_task(send_speaking(ctx, "stop"))

    await session.start(
        room=ctx.room,
        agent=KebbiAssistant(),
        room_input_options=RoomInputOptions(),
        room_output_options=RoomOutputOptions(),
    )

    # تحية أولية
    await session.generate_reply(instructions="قل: هلا، أنا حاضر. احچي وياي.")

if __name__ == "__main__":
    # هذا يشغّل CLI الخاص بـ livekit-agents (start/connect/dev...)
    agents.cli.run_app(
        agents.WorkerOptions(
            entrypoint_fnc=entrypoint,
            agent_name=AGENT_NAME,
        )
    )
