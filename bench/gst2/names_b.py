"""Coined merchant words of the split train_b. New first and second parts, so none occurs in names.py or in version 1."""
from __future__ import annotations

_A = [("Aditi", "अदिति"), ("Bela", "बेला"), ("Charu", "चारु"), ("Dhruv", "ध्रुव"), ("Eka", "एका"), ("Falgun", "फाल्गुन"), ("Garg", "गर्ग"), ("Hansa", "हंसा"), ("Ila", "इला"),
      ("Jivan", "जीवन"), ("Ketan", "केतन"), ("Lila", "लीला"), ("Mayur", "मयूर"), ("Nitin", "नितिन"), ("Ojas", "ओजस"), ("Pallav", "पल्लव"), ("Rajat", "रजत"), ("Sarla", "सरला"),
      ("Taru", "तरु"), ("Urmi", "उर्मि"), ("Vasant", "वसंत"), ("Yamuna", "यमुना"), ("Zeel", "झील"), ("Bodhi", "बोधि"), ("Kush", "कुश"), ("Malti", "मालती"), ("Parth", "पार्थ"),
      ("Sharad", "शरद"), ("Tanvi", "तन्वी"), ("Vinay", "विनय")]
_B = [("angan", "आंगन"), ("bhumi", "भूमि"), ("chhaya", "छाया"), ("dwar", "द्वार"), ("gram", "ग्राम"), ("hastak", "हस्तक"), ("kalash", "कलश"), ("mandal", "मंडल"), ("nagari", "नगरी"),
      ("pankh", "पंख"), ("rashmi", "रश्मि"), ("sadan", "सदन"), ("taal", "ताल"), ("udyan", "उद्यान"), ("vedika", "वेदिका"), ("yatra", "यात्रा"), ("zankar", "झंकार"), ("smriti", "स्मृति")]
POOL_B = [(a + b, ah + bh) for b, bh in _B for a, ah in _A]
