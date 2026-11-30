import voice_input


def test_supported_languages_include_indian_and_international():
    codes = {entry["code"] for entry in voice_input.get_language_options()}
    expected_indian = {
        "en-IN",
        "kn-IN",
        "hi-IN",
        "te-IN",
        "ta-IN",
        "ml-IN",
        "mr-IN",
        "bn-IN",
        "gu-IN",
        "pa-Guru-IN",
        "ur-IN",
    }
    assert expected_indian.issubset(codes)
    assert len(codes) >= 15


def test_parse_full_english_transcript():
    transcript = (
        "Name Test Applicant date of birth 14 May 1998 "
        "address 12 MG Road, Bengaluru phone 9876543210"
    )
    parsed = voice_input.parse_transcript_to_applicant_details(transcript, mode="full")

    assert parsed["name"] == "Test Applicant"
    assert parsed["dob"] == "1998-05-14"
    assert parsed["address"] == "12 MG Road, Bengaluru"
    assert parsed["phone"] == "9876543210"


def test_parse_preserves_original_indian_scripts():
    kannada_name = "ಪರೀಕ್ಷಾ ಅರ್ಜಿದಾರ"
    hindi_address = "12 एमजी रोड, बेंगलुरु"
    tamil_name = "சோதனை விண்ணப்பதாரர்"

    assert (
        voice_input.parse_transcript_to_applicant_details(kannada_name, mode="name")["name"]
        == kannada_name
    )
    assert (
        voice_input.parse_transcript_to_applicant_details(hindi_address, mode="address")[
            "address"
        ]
        == hindi_address
    )
    assert (
        voice_input.parse_transcript_to_applicant_details(tamil_name, mode="name")["name"]
        == tamil_name
    )


def test_parse_dob_formats_and_empty_transcript():
    assert (
        voice_input.parse_transcript_to_applicant_details("14/05/1998", mode="dob")["dob"]
        == "1998-05-14"
    )
    assert (
        voice_input.parse_transcript_to_applicant_details("14th May 1998", mode="dob")["dob"]
        == "1998-05-14"
    )
    assert voice_input.parse_transcript_to_applicant_details("   ", mode="full") == {}


def test_parse_multilingual_full_sentence_kannada_and_hindi():
    kn_full = "ಹೆಸರು ಪರೀಕ್ಷಾ ಅರ್ಜಿದಾರ ಜನ್ಮ ದಿನಾಂಕ 1998-05-14 ವಿಳಾಸ 12 ಎಂಜಿ ರೋಡ್ ಬೆಂಗಳೂರು"
    parsed_kn = voice_input.parse_transcript_to_applicant_details(kn_full, mode="full")
    assert parsed_kn["name"] == "ಪರೀಕ್ಷಾ ಅರ್ಜಿದಾರ"
    assert parsed_kn["dob"] == "1998-05-14"
    assert parsed_kn["address"] == "12 ಎಂಜಿ ರೋಡ್ ಬೆಂಗಳೂರು"

    hi_full = "नाम परीक्षा आवेदक जन्म तिथि 14/05/1998 पता 12 एमजी रोड बेंगलुरु"
    parsed_hi = voice_input.parse_transcript_to_applicant_details(hi_full, mode="full")
    assert parsed_hi["name"] == "परीक्षा आवेदक"
    assert parsed_hi["dob"] == "1998-05-14"
    assert parsed_hi["address"] == "12 एमजी रोड बेंगलुरु"
