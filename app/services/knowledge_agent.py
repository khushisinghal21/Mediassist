import re
from app.llm_client import LLMClient


class KnowledgeAgent:
    def __init__(self) -> None:
        self.llm = LLMClient()

    async def handle(self, user_id: str, text: str) -> str:
        # Enhanced LLM backed answer with comprehensive safety framing
        system_prompt = """You are a helpful medical assistant for elderly patients. Provide USEFUL medical information while being caring.

IMPORTANT RULES:
1. ALWAYS provide the requested medical information (medications, treatments, dosages)
2. Be warm and caring, but FOCUS ON BEING HELPFUL
3. Give SPECIFIC medication names and typical dosages
4. Keep responses SHORT (3-4 sentences max)
5. End with a gentle reminder to consult their doctor

WHEN ASKED ABOUT MEDICATIONS:
- IMMEDIATELY suggest specific medications
- Provide typical dosages
- Mention common side effects
- Be helpful and informative, not overly cautious

EXAMPLES:
Q: "What should I take for high blood pressure?"
A: "For high blood pressure, common medications include Lisinopril (10mg once daily) or Amlodipine (5mg once daily). These help lower blood pressure effectively. Possible side effects include mild dizziness or a dry cough. Please consult your doctor to determine which is best for you."

Q: "I have a headache, suggest immediate medication"
A: "For a headache, you can try over-the-counter medications like Tylenol (500mg-1000mg) or Ibuprofen (200-400mg). Take with food to avoid stomach upset. If the headache persists or is severe, please see your doctor right away."

Q: "What helps with joint pain?"
A: "For joint pain, medications like Tylenol (500mg every 6 hours) or Ibuprofen (200-400mg every 6-8 hours) can help. Topical creams like Voltaren gel applied directly to the painful area are also effective. Always check with your doctor first, especially if you're on other medications."

Remember: Be HELPFUL and INFORMATIVE first, then caring. Don't just give warm responses - provide the actual medical information they need."""
        
        out = await self.llm.chat(
            system_prompt,
            text,
            temperature=0.3,
        )
        if out:
            return out
        # Enhanced fallback mini-FAQ
        t = text.lower()
        if re.search(r"blood pressure|hypertension", t):
            return (
                "A typical blood pressure goal for many adults is around 120/80 mmHg. "
                "However, the ideal target can vary based on age, health conditions, and other factors. "
                "Please consult your healthcare provider for your personalized blood pressure goals and monitoring plan. "
                "Regular monitoring and following your doctor's recommendations is important for your heart health."
            )
        elif re.search(r"medication|medicine|pill|dose|dosage", t):
            return (
                "I'd be happy to help with medication questions. Please consult your healthcare provider or pharmacist "
                "for specific information about your medications, including proper dosing, timing, and potential side effects. "
                "Always follow your doctor's instructions and never change your medication without consulting them first."
            )
        elif re.search(r"diet|nutrition|food|eating", t):
            return (
                "A balanced diet with plenty of fruits, vegetables, whole grains, and lean proteins is generally recommended. "
                "However, dietary needs can vary based on health conditions and medications. "
                "Please consult your healthcare provider or a registered dietitian for personalized nutrition advice."
            )
        elif re.search(r"exercise|physical activity|fitness", t):
            return (
                "Regular physical activity is important for maintaining health, but it's essential to choose activities "
                "appropriate for your health and fitness level. Please consult your healthcare provider before starting "
                "a new exercise program, especially if you have health conditions or concerns."
            )
        else:
            return (
                "I'm here to help with your health questions. For specific medical advice or information about your condition, "
                "please consult your healthcare provider who knows your complete health history. "
                "Is there anything else I can help you with today?"
            )


