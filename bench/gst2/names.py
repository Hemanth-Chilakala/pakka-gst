"""Coined merchant words for the version 2 splits. None of them occurs in version 1, and none is in two splits."""
from __future__ import annotations

from bench.gst.content import COINED

_A = [("Ajay", "अजय"), ("Bal", "बाल"), ("Chitra", "चित्र"), ("Daksh", "दक्ष"), ("Ekta", "एकता"), ("Girish", "गिरीश"), ("Gokul", "गोकुल"), ("Harsh", "हर्ष"), ("Ishan", "ईशान"),
      ("Kamal", "कमल"), ("Kesar", "केसर"), ("Lalit", "ललित"), ("Mahi", "माही"), ("Manas", "मानस"), ("Mitra", "मित्र"), ("Mukta", "मुक्ता"), ("Nand", "नंद"), ("Navin", "नवीन"),
      ("Param", "परम"), ("Pavan", "पवन"), ("Prem", "प्रेम"), ("Rishi", "ऋषि"), ("Rohit", "रोहित"), ("Sameer", "समीर"), ("Shanti", "शांति"), ("Siddh", "सिद्ध"), ("Soma", "सोम"),
      ("Sudha", "सुधा"), ("Suman", "सुमन"), ("Tej", "तेज"), ("Tulsi", "तुलसी"), ("Usha", "उषा"), ("Varun", "वरुण"), ("Vijay", "विजय"), ("Vimal", "विमल"), ("Zarna", "झरना")]
_B = [("dham", "धाम"), ("kiran", "किरण"), ("prabha", "प्रभा"), ("jeet", "जीत"), ("vardhan", "वर्धन"), ("kosh", "कोष"), ("vihar", "विहार"), ("lok", "लोक"), ("nidhi", "निधि"),
      ("shakti", "शक्ति"), ("vani", "वाणी"), ("teerth", "तीर्थ"), ("mala", "माला"), ("vansh", "वंश"), ("raag", "राग"), ("disha", "दिशा"), ("bindu", "बिंदु"), ("rekha", "रेखा"),
      ("stambh", "स्तंभ"), ("vriksh", "वृक्ष")]
_OLD = {a.lower() for a, _ in COINED}
WORDS = [(a + b, ah + bh) for b, bh in _B for a, ah in _A if (a + b).lower() not in _OLD]
POOLS = {"train": [w for i, w in enumerate(WORDS) if i % 5 < 3], "calibrate2": WORDS[3::5], "test2": WORDS[4::5]}
