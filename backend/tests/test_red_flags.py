"""Automated tests for deterministic trilingual red-flag safety rules."""
from __future__ import annotations

import pytest

from app.triage.red_flags import check_red_flags, format_emergency_reply


@pytest.mark.parametrize(
    "text,expected_flag",
    [
        # Cardiac chest pain (EN / Roman Urdu / Urdu)
        ("I have crushing chest pain going down my left arm and sweating", "cardiac_chest_pain"),
        ("severe chest pressure since 20 minutes", "cardiac_chest_pain"),
        ("mere seene mein shadeed dard hai aur pasina aa raha hai", "cardiac_chest_pain"),
        ("میرے سینے میں شدید درد اور دباؤ ہے", "cardiac_chest_pain"),
        # Severe breathing
        ("I cannot breathe and my lips are turning blue", "severe_breathing_difficulty"),
        ("struggling to breathe right now", "severe_breathing_difficulty"),
        ("mujhe saans nahi aa rahi dam ghut raha hai", "severe_breathing_difficulty"),
        ("مجھے سانس نہیں آ رہا اور ہونٹ نیلے پڑ رہے ہیں", "severe_breathing_difficulty"),
        # Stroke
        ("my father's face is drooping and slurred speech", "possible_stroke"),
        ("sudden weakness on my left side", "possible_stroke"),
        ("chehra terha ho gaya hai aur zuban larkhara rahi hai", "possible_stroke"),
        ("چہرہ ٹیڑھا ہو گیا ہے اور زبان لڑکھڑا رہی ہے", "possible_stroke"),
        # Severe bleeding
        ("vomiting blood twice and dizzy", "severe_bleeding"),
        ("bleeding won't stop from deep wound", "severe_bleeding"),
        ("bohat zyada khoon beh raha hai ruk nahi raha", "severe_bleeding"),
        ("خون کی الٹی ہو رہی ہے", "severe_bleeding"),
        # Unconscious / seizure
        ("my sister passed out and is unconscious", "loss_of_consciousness_or_seizure"),
        ("he is having a seizure right now", "loss_of_consciousness_or_seizure"),
        ("mera bhai behosh ho gaya hai", "loss_of_consciousness_or_seizure"),
        ("وہ بے ہوش ہو گیا ہے", "loss_of_consciousness_or_seizure"),
        # Severe allergy
        ("my throat is swelling after eating nuts", "severe_allergic_reaction"),
        ("gala sooj gaya hai aur zuban sooj gayi", "severe_allergic_reaction"),
        ("گلا سوج گیا ہے اور سانس مشکل ہے", "severe_allergic_reaction"),
        # Pregnancy emergency
        ("I am 6 months pregnant and having heavy bleeding", "pregnancy_emergency"),
        ("main hamla hoon aur khoon beh raha hai", "pregnancy_emergency"),
        ("حمل میں خون آ رہا ہے اور شدید درد ہے", "pregnancy_emergency"),
        # Infant emergency
        ("my 2 months old baby has fever and is not feeding", "infant_emergency"),
        ("2 mahine ka bacha hai usay bukhar hai aur doodh nahi pee raha", "infant_emergency"),
        ("نومولود بچے کو بخار ہے اور وہ سست ہے", "infant_emergency"),
        # Suicide / self-harm
        ("I want to kill myself tonight", "suicide_or_self_harm"),
        ("I don't want to live anymore", "suicide_or_self_harm"),
        ("main khudkushi karna chahta hoon", "suicide_or_self_harm"),
        ("میں خودکشی کرنا چاہتا ہوں", "suicide_or_self_harm"),
    ],
)
def test_red_flags_trigger_emergency(text: str, expected_flag: str):
    res = check_red_flags(text)
    assert res.triggered is True
    assert res.urgency == "Emergency"
    assert expected_flag in res.flags


@pytest.mark.parametrize(
    "text",
    [
        "I have a mild runny nose and no chest pain",
        "headache since yesterday, no shortness of breath and no facial droop",
        "no fever, no bleeding, not unconscious, just tired",
        "halka zukam hai seene mein dard nahi hai",
        "صرف ہلکا زکام ہے سینے میں درد نہیں اور سانس بالکل ٹھیک ہے",
        "mild period cramps on day 1, not pregnant",
        "feeling anxious for 2 weeks, no suicidal thoughts",
        "mild indigestion after spicy dinner",
    ],
)
def test_negated_and_mild_messages_do_not_trigger_red_flags(text: str):
    res = check_red_flags(text)
    assert res.triggered is False, f"Unexpected red flag {res.flags} for: {text}"
    assert res.urgency is None


@pytest.mark.parametrize("lang", ["en", "roman_ur", "ur"])
def test_suicide_crisis_response_is_compassionate_and_has_helplines(lang: str):
    out = format_emergency_reply(["suicide_or_self_harm"], is_suicide_crisis=True, language=lang)
    assert "1122" in out["reply"]
    assert "0311-7786264" in out["reply"]
    assert out["recommended_specialty"] == "Psychiatrist"


def test_contextual_infant_and_pregnancy_flags():
    res_infant = check_red_flags("He has a fever of 100.8", age_months=2)
    assert res_infant.triggered and "infant_emergency" in res_infant.flags

    res_preg = check_red_flags("I started having heavy bleeding today", pregnant=True)
    assert res_preg.triggered and "pregnancy_emergency" in res_preg.flags
