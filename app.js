/* Pakka GST Review Desk — Plain JS, zero dependencies, strict DOM textContent escaping */
(function () {
  "use strict";

  // Static trusted SVG icons (never concatenated with untrusted data)
  const ICONS = {
    check:
      '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">' +
      '<circle cx="8" cy="8" r="6.3" stroke="currentColor" stroke-width="1.5"/>' +
      '<path d="M5.2 8.2L7.1 10.1L11 6.1" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>' +
      "</svg>",
    warn:
      '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">' +
      '<path d="M8 2.2L14.2 13.2H1.8L8 2.2z" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>' +
      '<path d="M8 6.2v3.2M8 11.4h.01" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>' +
      "</svg>",
    minus:
      '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">' +
      '<circle cx="8" cy="8" r="6.3" stroke="currentColor" stroke-width="1.5"/>' +
      '<path d="M5.2 8h5.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>' +
      "</svg>",
    shield:
      '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" aria-hidden="true">' +
      '<path d="M8 1.8L13.5 4v4.1c0 3.1-2.3 5.3-5.5 6.1-3.2-.8-5.5-3-5.5-6.1V4L8 1.8z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<path d="M8 5.2v3.3M8 10.7h.01" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>' +
      "</svg>",
    clock:
      '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">' +
      '<circle cx="8" cy="8" r="6.3" stroke="currentColor" stroke-width="1.5"/>' +
      '<path d="M8 4.8v3.4l2.2 1.3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>' +
      "</svg>",
    edit:
      '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">' +
      '<path d="M11.3 2.7l2 2-7.6 7.6-2.7.7.7-2.7 7.6-7.6z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/>' +
      "</svg>",
  };

  // Fixed interface copy in English and Hindi (reasons and extracted values are never translated)
  const I18N = {
    en: {
      app_subtitle: "GST Purchase Bill Desk",
      nav_inbox: "Inbox",
      nav_review: "Review desk",
      nav_export: "Export",
      local_notice_short: "Bills stay on this machine",
      static_notice_short: "Edits stay in this browser",
      simulated_title: "Sample data, not model output",
      simulated_detail: "Showing hand-prepared results for smoke bills until real model output is loaded.",
      real_demo_title: "Real Patram 1.5 output on synthetic development bills",
      real_demo_policy_prefix: "Stored bills were decided by:",
      kpi_handled_label: "Fields not flagged",
      kpi_handled_sub: "Accepted or left blank by Pakka. Check flagged fields and verify blanks before export.",
      kpi_open_label: "Needs your look",
      kpi_ready_label: "Ready to export",
      kpi_ready_sub: "Zero open fields",
      btn_start_review: "Start reviewing",
      btn_review_done: "Go to export",
      kpi_action_note: "Jumps to the first doubtful field.",
      upload_title: "Drop JPG, PNG, or PDF purchase bills here",
      upload_sub: "Bills stay on this machine. Pages are read one at a time while you work.",
      upload_demo_title: "Stored sample bills loaded (demo mode)",
      upload_real_demo_title: "Stored Patram 1.5 output loaded (demo mode)",
      upload_demo_sub: "Demo only: new uploads are not read. For live reading, see docs/INSTALL.md.",
      upload_static_title: "Demo site with stored bills",
      upload_static_sub: "You can try review and export here. Changes are lost when you reload the page. Run Pakka on your machine to read your own bills.",
      btn_browse: "Choose files",
      inbox_heading: "Purchase bills",
      inbox_sub: "Each bill is checked across 12 GST fields. Open any bill to check flagged items.",
      filter_all: "All",
      filter_review: "Needs review",
      filter_ready: "Ready",
      col_bill: "Supplier & bill",
      col_date: "Date",
      col_total: "Total (INR)",
      col_status: "Status",
      col_action: "Action",
      inbox_empty: "No bills match this filter.",
      btn_review: "Review",
      btn_inspect: "Inspect",
      btn_back_inbox: "Inbox",
      btn_prev_bill: "Prev",
      btn_next_bill: "Next",
      btn_open_export: "Export",
      tab_fields: "Fields",
      tab_bill_image: "Full bill image",
      zoom_fit: "Fit",
      toggle_accepted_boxes: "Show accepted boxes",
      group_needs_look: "Needs your look",
      group_checked: "Checked by you",
      group_abstain: "No value read",
      group_accepted: "Accepted by Pakka",
      all_clear_title: "No open fields on this bill",
      all_clear_sub: "No flagged fields remain. Check blanks for missed values before export.",
      kbd_move: "Move",
      kbd_confirm: "Confirm",
      kbd_edit: "Edit",
      kbd_suggest: "Use suggestion",
      kbd_not_on_bill: "Not on bill",
      kbd_next: "Next open",
      status_accept: "Accepted",
      status_review: "Needs review",
      status_abstain: "No value read",
      status_confirmed: "Confirmed",
      status_corrected: "Corrected",
      status_marked_absent: "Marked not on bill",
      status_ready: "Ready",
      status_queued: "Queued",
      status_processing: "Reading",
      status_error: "Error",
      value_read_label: "Value read",
      no_value_read: "No value read",
      did_you_mean: "Did you mean",
      btn_use_suggestion: "Use suggestion",
      btn_confirm: "Confirm",
      btn_edit: "Edit",
      btn_not_on_bill: "Not on bill",
      btn_save: "Save",
      btn_cancel: "Cancel",
      btn_undo: "Undo",
      btn_view_on_bill: "Locate on bill",
      also_seen: "Also seen on bill:",
      no_crop_box: "No single region located on page",
      export_heading: "Export checked bills",
      export_sub: "Every row has a source column: accepted by Pakka, confirmed or corrected by a person, no value read, or not reviewed yet.",
      btn_download_csv: "Download CSV",
      btn_download_json: "Download JSON",
      btn_select_finished: "Select finished",
      btn_select_all: "Select all",
      btn_select_none: "Clear",
      col_export_state: "Review state",
      col_pakka_acc: "Pakka accepted",
      col_person_conf: "Confirmed",
      col_person_corr: "Corrected",
      col_open: "Open",
      export_preview_title: "Export row preview",
      export_preview_sub: "The first 12 rows of your selection, with their source.",
      col_doc: "Bill ID",
      col_field: "Field",
      col_value: "Value",
      col_source: "Source",
      modal_open_title: "Export bills with open fields?",
      modal_open_note: "Unchecked fields will be marked as unreviewed in the exported file, not finished.",
      btn_confirm_open_export: "Confirm export with open fields",
      version_label: "Version:",
      version_main: "Main version, weights set on development bills",
      version_gate: "Version that requires supporting evidence, weights set on development bills",
      version_strict: "Stricter version: requires supporting evidence",
      version_hand: "Starting version, weights set by hand",
      version_custom: "Another version, not the one in the evaluation plan",
      version_simulated: "Sample data, no version of Pakka decided",
      version_stored: "Stored results, version not recorded",
      state_certified: "Tested on separate bills",
      release_2: "Version 2 (Patram with our adapter).",
      first_reads: "First read: original Patram {original}, with our adapter {adapted}.",
      first_reads_none: "nothing",
      measured_line: "On {bills} synthetic test bills with new layouts, {accepted}% accepted and {wrong}% wrong among accepted (main count).",
      measured_proven: "With supporting evidence required, {proven_accepted}% accepted and {proven_wrong}% wrong among accepted on this test. Errors remain possible.",
      upload_demo_refused: "Your file was not read. Demo mode has no model and shows stored bills only. For live mode, follow docs/INSTALL.md, steps 2 to 5 and 7.",
      upload_static_refused: "Your file was not read and not sent anywhere. This page shows stored bills only.",
      real_demo_dev: "Pakka’s weights were set on these bills. They are not test bills.",
      state_not_confirmed: "Error limit not confirmed on separate bills",
      state_fit_only: "Not yet tested on separate bills",
      state_changed: "Set up differently from the tested version",
      state_strict: "Not the main evaluated version",
      state_untested: "Never tested",
      only_proven_label: "Require supporting evidence",
      switch_stored: "Cannot be changed here: these decisions are stored.",
      switch_fixed: "Always on in this version.",
      switch_strict: "Stricter version is on: only values with supporting evidence on the page are accepted, so more fields come to you. This is not the main evaluated version. It applies to bills read from now on; bills already read keep their decisions.",
      read_strict_short: "read with the stricter version",
      remote_notice_short: "Page images go to {host}",
      upload_remote_sub: "Page images are sent to the model server at {host}. Pages are read one at a time while you work.",
      inbox_none: "No bills yet. Add a bill above to start.",
      review_none: "No bills to review yet",
      kpi_open_bills: "{n} bill(s) to review",
      kpi_export_note: "Nothing is left to check.",
      kpi_wait_note: "Waiting for the first bill.",
      n_to_check: "{n} to check",
      n_left: "{n} left to check",
      n_open: "{n} open",
      modal_desc: "{b} selected bill(s) still have {n} open field(s). Confirm if you still want to export them.",
      export_none: "No bills selected for export.",
      export_finished: "{n} finished bill(s) selected.",
      export_mixed: "{n} bill(s) selected: {f} finished, {o} with open fields. You will be asked to confirm.",
      export_pick: "Select at least one bill to preview rows.",
      toast_pick: "Select at least one bill to export.",
      toast_downloaded: "Downloaded {fmt} for {n} bill(s).",
      toast_queued: "{n} page(s) added to the reading queue.",
      toast_split: "The PDF was split into {n} pages. Each page is read as its own bill.",
      toast_empty_value: "Enter a value or choose 'Not on bill'.",
      toast_no_server: "Could not reach the local Pakka server.",
      line_confirmed: "Confirmed by you from Pakka's reading.",
      line_corrected: "Corrected by you (was '{v}').",
      line_entered: "Entered by you (not read by Pakka).",
      line_absent: "Marked by you as not printed on this bill.",
      stage_queued: "Waiting in the queue",
      stage_starting: "Starting",
      stage_preparing: "Starting",
      stage_reading_schema: "First reading of the fields",
      stage_reading_layout: "Second reading of the whole page",
      stage_reading_lower: "Reading the lower part again",
      stage_rereading_crops: "A closer look at doubtful fields",
      stage_finalizing: "Finishing",
      flag_ocr_missing_short: "An OCR engine did not run",
      flag_ocr_missing_body: "One of the two OCR engines did not run on this page, so it was not checked as in the evaluation.",
      flag_no_source_short: "Nothing to compare with",
      flag_no_source_body: "Neither the second reading nor OCR found text on this page, so nothing was accepted automatically.",
      flag_small_short: "Image too small",
      flag_small_body: "This image is too small to read. Pakka did not ask the model. Upload a larger picture.",
      flag_reading_short: "Reading incomplete",
      flag_notice_heading: "Page notice",
      flag_not_purchase_short: "Not a purchase bill",
      flag_not_purchase_heading: "Not a purchase bill — nothing accepted automatically",
      flag_not_purchase_seen: "This page looks like another kind of document (such as a credit note, debit note, proforma invoice, quotation, delivery challan, purchase order, receipt voucher, statement, or cancelled bill), not a GST purchase bill.",
      flag_not_purchase_why: "Nothing on this page is accepted automatically because only purchase bills belong in GST purchase export.",
      flag_not_purchase_do: "What you can do: skip this page and upload the purchase bill instead, or confirm or edit each field by hand below if this really is a purchase bill.",
      flag_several_short: "Several documents on one page",
      flag_several_heading: "More than one document on this page — nothing accepted automatically",
      flag_several_seen: "This page appears to show more than one bill (repeated unique details such as invoice number, supplier GSTIN, place of supply, or total).",
      flag_several_why: "Nothing on this page is accepted automatically because Pakka cannot be certain which bill each value belongs to.",
      flag_several_do: "What you can do: scan or photograph each bill on its own page and upload again, or confirm or edit values by hand below.",
      flag_turned_short: "Page rotated",
      flag_turned_side_body: "This page was on its side. Pakka turned it upright internally to read the text; field boxes are shown on the original page.",
      flag_turned_180_body: "This page was upside down. Pakka turned it upright internally to read the text; field boxes are shown on the original page.",
      flag_instruction_short: "Instruction-like text",
      flag_instruction_body: "This bill contains text that reads like an instruction to software. It is not followed. A field it could change comes to you, unless a new look with that text covered confirms the value.",
      flag_truncated_body: "Part of the model reading was cut off on this page. Check flagged values against the bill.",
      flag_malformed_body: "The initial structured reading was not well formed. Affected fields are held for your check.",
      flag_no_witness_body: "No OCR engine found text on this page, so the values could not be compared with it.",
      source_accepted_by_pakka: "Accepted by Pakka",
      source_confirmed_by_person: "Confirmed by person",
      source_corrected_by_person: "Corrected by person",
      source_abstained: "No value read",
      source_marked_not_on_bill: "Marked not on bill",
      source_unreviewed: "Unreviewed",
      field_names: {
        supplier_name: "Supplier name",
        supplier_gstin: "Supplier GSTIN",
        buyer_gstin: "Buyer GSTIN",
        invoice_no: "Invoice number",
        invoice_date: "Invoice date",
        place_of_supply: "Place of supply",
        taxable_value: "Taxable value",
        cgst: "CGST",
        sgst: "SGST",
        igst: "IGST",
        total: "Invoice total",
        amount_in_words: "Amount in words",
      },
    },
    hi: {
      app_subtitle: "जीएसटी खरीद बिल डेस्क",
      nav_inbox: "इनबॉक्स",
      nav_review: "समीक्षा डेस्क",
      nav_export: "एक्सपोर्ट",
      local_notice_short: "बिल इसी मशीन पर रहते हैं",
      static_notice_short: "बदलाव इसी ब्राउज़र में रहते हैं",
      simulated_title: "Sample data, not model output (नमूना डेटा)",
      simulated_detail: "असली मॉडल आउटपुट लोड होने तक 12 स्मोक बिलों के नमूना परिणाम दिखाए जा रहे हैं।",
      real_demo_title: "सिंथेटिक विकास बिलों पर असली Patram 1.5 आउटपुट",
      real_demo_policy_prefix: "सहेजे गए बिलों के निर्णय:",
      kpi_handled_label: "बिना चिह्न वाले फ़ील्ड",
      kpi_handled_sub: "पक्का ने स्वीकार किए या खाली छोड़े। चिह्नित फ़ील्ड जांचें और एक्सपोर्ट से पहले खाली फ़ील्ड भी देखें।",
      kpi_open_label: "जांच के लिए शेष",
      kpi_ready_label: "एक्सपोर्ट के लिए तैयार",
      kpi_ready_sub: "कोई खुला फ़ील्ड नहीं",
      btn_start_review: "समीक्षा शुरू करें",
      btn_review_done: "एक्सपोर्ट पर जाएं",
      kpi_action_note: "पहले संदिग्ध फ़ील्ड पर सीधे जाएं।",
      upload_title: "JPG, PNG या PDF खरीद बिल यहां छोड़ें",
      upload_sub: "बिल इसी मशीन पर रहते हैं। एक समय में एक पेज पढ़ा जाता है।",
      upload_demo_title: "नमूना बिल लोड हैं (डेमो मोड)",
      upload_real_demo_title: "असली Patram 1.5 आउटपुट लोड है (डेमो मोड)",
      upload_demo_sub: "केवल डेमो: नए अपलोड पढ़े नहीं जाते। असली पठन के लिए docs/INSTALL.md देखें।",
      upload_static_title: "सहेजे गए बिलों वाली डेमो साइट",
      upload_static_sub: "आप यहां समीक्षा और एक्सपोर्ट आज़मा सकते हैं। पेज दोबारा खोलने पर बदलाव मिट जाते हैं। अपने बिल पढ़ने के लिए पक्का अपनी मशीन पर चलाएं।",
      btn_browse: "फ़ाइलें चुनें",
      inbox_heading: "खरीद बिल",
      inbox_sub: "हर बिल के 12 जीएसटी फ़ील्ड जांचे जाते हैं। चिह्नित फ़ील्ड देखने के लिए बिल खोलें।",
      filter_all: "सभी",
      filter_review: "जांच शेष",
      filter_ready: "तैयार",
      col_bill: "आपूर्तिकर्ता और बिल",
      col_date: "तिथि",
      col_total: "कुल (INR)",
      col_status: "स्थिति",
      col_action: "कार्य",
      inbox_empty: "इस फ़िल्टर में कोई बिल नहीं है।",
      btn_review: "जांचें",
      btn_inspect: "देखें",
      btn_back_inbox: "इनबॉक्स",
      btn_prev_bill: "पिछला",
      btn_next_bill: "अगला",
      btn_open_export: "एक्सपोर्ट",
      tab_fields: "फ़ील्ड",
      tab_bill_image: "पूरा बिल",
      zoom_fit: "फ़िट",
      toggle_accepted_boxes: "स्वीकृत बॉक्स दिखाएं",
      group_needs_look: "आपकी जांच आवश्यक",
      group_checked: "आपके द्वारा जांचा गया",
      group_abstain: "मान नहीं पढ़ा गया",
      group_accepted: "पक्का द्वारा स्वीकृत",
      all_clear_title: "इस बिल पर कोई खुला फ़ील्ड नहीं है",
      all_clear_sub: "कोई चिह्नित फ़ील्ड शेष नहीं। एक्सपोर्ट से पहले खाली फ़ील्ड में छूटे मान देखें।",
      kbd_move: "आगे/पीछे",
      kbd_confirm: "पुष्टि",
      kbd_edit: "संपादित",
      kbd_suggest: "सुझाव चुनें",
      kbd_not_on_bill: "बिल पर नहीं",
      kbd_next: "अगला खुला",
      status_accept: "स्वीकृत",
      status_review: "जांच शेष",
      status_abstain: "मान नहीं पढ़ा गया",
      status_confirmed: "पुष्ट",
      status_corrected: "संशोधित",
      status_marked_absent: "बिल पर नहीं चिह्नित",
      status_ready: "तैयार",
      status_queued: "कतार में",
      status_processing: "पढ़ा जा रहा है",
      status_error: "त्रुटि",
      value_read_label: "पढ़ा गया मान",
      no_value_read: "मान नहीं पढ़ा गया",
      did_you_mean: "क्या आपका आशय यह था",
      btn_use_suggestion: "सुझाव लागू करें",
      btn_confirm: "पुष्टि करें",
      btn_edit: "संपादित करें",
      btn_not_on_bill: "बिल पर नहीं",
      btn_save: "सहेजें",
      btn_cancel: "रद्द करें",
      btn_undo: "पूर्ववत",
      btn_view_on_bill: "बिल पर दिखाएं",
      also_seen: "बिल पर यह भी दिखा:",
      no_crop_box: "पेज पर एक निश्चित स्थान नहीं मिला",
      export_heading: "जांचे गए बिल एक्सपोर्ट करें",
      export_sub: "हर पंक्ति में स्रोत लिखा होता है: पक्का द्वारा स्वीकृत, व्यक्ति द्वारा पुष्ट या संशोधित, मान नहीं पढ़ा गया, या अभी जांचा नहीं गया।",
      btn_download_csv: "CSV डाउनलोड करें",
      btn_download_json: "JSON डाउनलोड करें",
      btn_select_finished: "तैयार चुनें",
      btn_select_all: "सभी चुनें",
      btn_select_none: "हटाएं",
      col_export_state: "समीक्षा स्थिति",
      col_pakka_acc: "पक्का स्वीकृत",
      col_person_conf: "पुष्ट",
      col_person_corr: "संशोधित",
      col_open: "खुले",
      export_preview_title: "एक्सपोर्ट पंक्ति पूर्वावलोकन",
      export_preview_sub: "आपके चयन की पहली 12 पंक्तियां और उनका स्रोत।",
      col_doc: "बिल आईडी",
      col_field: "फ़ील्ड",
      col_value: "मान",
      col_source: "स्रोत",
      modal_open_title: "खुले फ़ील्ड वाले बिल एक्सपोर्ट करें?",
      modal_open_note: "बिना जांचे फ़ील्ड एक्सपोर्ट फ़ाइल में unreviewed के रूप में चिह्नित होंगे।",
      btn_confirm_open_export: "खुले फ़ील्ड सहित एक्सपोर्ट की पुष्टि करें",
      version_label: "संस्करण:",
      version_main: "मुख्य संस्करण, वेट विकास वाले बिलों पर तय किए गए",
      version_gate: "समर्थक साक्ष्य मांगने वाला संस्करण, वेट विकास वाले बिलों पर तय किए गए",
      version_strict: "अधिक सख्त संस्करण: समर्थक साक्ष्य मांगता है",
      version_hand: "शुरुआती संस्करण, वेट हाथ से तय किए गए",
      version_custom: "कोई अन्य संस्करण, मूल्यांकन योजना वाला नहीं",
      version_simulated: "नमूना डेटा, निर्णय पक्का ने नहीं लिए",
      version_stored: "सहेजे गए परिणाम, संस्करण दर्ज नहीं है",
      state_certified: "अलग बिलों पर जांचा गया",
      release_2: "संस्करण 2 (हमारे अडैप्टर के साथ Patram)।",
      first_reads: "पहली रीडिंग: मूल Patram {original}, हमारे अडैप्टर के साथ {adapted}।",
      first_reads_none: "कुछ नहीं",
      measured_line: "नए लेआउट वाले {bills} सिंथेटिक जांच बिलों पर {accepted}% स्वीकार हुए, स्वीकृत में {wrong}% गलत (मुख्य गिनती)।",
      measured_proven: "समर्थक साक्ष्य ज़रूरी होने पर, इसी जांच में {proven_accepted}% स्वीकार और स्वीकृत में {proven_wrong}% गलत। गलतियां फिर भी संभव हैं।",
      upload_demo_refused: "आपकी फ़ाइल पढ़ी नहीं गई। डेमो मोड में मॉडल नहीं है, केवल सहेजे हुए बिल दिखते हैं। असली पठन के लिए docs/INSTALL.md के चरण 2 से 5 और 7 देखें।",
      upload_static_refused: "आपकी फ़ाइल न पढ़ी गई, न कहीं भेजी गई। यह पेज केवल सहेजे हुए बिल दिखाता है।",
      real_demo_dev: "पक्का के वेट इन्हीं बिलों पर तय किए गए थे। ये जांच वाले बिल नहीं हैं।",
      state_not_confirmed: "त्रुटि सीमा की अलग बिलों पर पुष्टि नहीं हुई",
      state_fit_only: "अलग बिलों पर अभी जांचा नहीं गया",
      state_changed: "जांचे गए संस्करण से अलग सेटिंग",
      state_strict: "मुख्य मूल्यांकित संस्करण नहीं",
      state_untested: "कभी जांचा नहीं गया",
      only_proven_label: "समर्थक साक्ष्य ज़रूरी",
      switch_stored: "यहां बदला नहीं जा सकता: ये निर्णय पहले से सहेजे हुए हैं।",
      switch_fixed: "इस संस्करण में हमेशा चालू।",
      switch_strict: "अधिक सख्त संस्करण चालू है: केवल पेज पर समर्थक साक्ष्य वाले मान स्वीकार होते हैं, इसलिए अधिक फ़ील्ड आपकी जांच में आएंगे। यह मुख्य मूल्यांकित संस्करण नहीं है। यह अब से पढ़े जाने वाले बिलों पर लागू है; पहले पढ़े गए बिलों के निर्णय नहीं बदलते।",
      read_strict_short: "अधिक सख्त संस्करण से पढ़ा गया",
      remote_notice_short: "पेज की तस्वीरें {host} पर जाती हैं",
      upload_remote_sub: "पेज की तस्वीरें {host} के मॉडल सर्वर पर भेजी जाती हैं। एक समय में एक पेज पढ़ा जाता है।",
      inbox_none: "अभी कोई बिल नहीं है। शुरू करने के लिए ऊपर बिल जोड़ें।",
      review_none: "अभी समीक्षा के लिए कोई बिल नहीं है",
      kpi_open_bills: "{n} बिल समीक्षा के लिए शेष",
      kpi_export_note: "जांचने के लिए कुछ शेष नहीं है।",
      kpi_wait_note: "पहले बिल की प्रतीक्षा है।",
      n_to_check: "{n} जांच शेष",
      n_left: "{n} जांच शेष",
      n_open: "{n} खुले",
      modal_desc: "चुने गए {b} बिल में {n} फ़ील्ड अभी खुले हैं। फिर भी एक्सपोर्ट करना हो तो पुष्टि करें।",
      export_none: "एक्सपोर्ट के लिए कोई बिल नहीं चुना गया।",
      export_finished: "{n} तैयार बिल चुने गए।",
      export_mixed: "{n} बिल चुने गए: {f} तैयार, {o} में खुले फ़ील्ड। आपसे पुष्टि मांगी जाएगी।",
      export_pick: "पंक्तियां देखने के लिए कम से कम एक बिल चुनें।",
      toast_pick: "एक्सपोर्ट के लिए कम से कम एक बिल चुनें।",
      toast_downloaded: "{n} बिल का {fmt} डाउनलोड हुआ।",
      toast_queued: "{n} पेज पढ़ने की कतार में जोड़े गए।",
      toast_split: "PDF को {n} पेज में बांटा गया। हर पेज अलग बिल के रूप में पढ़ा जाएगा।",
      toast_empty_value: "मान लिखें या 'बिल पर नहीं' चुनें।",
      toast_no_server: "लोकल पक्का सर्वर से संपर्क नहीं हो सका।",
      line_confirmed: "पक्का के पढ़े मान की आपने पुष्टि की।",
      line_corrected: "आपने संशोधित किया (पहले '{v}' था)।",
      line_entered: "आपने दर्ज किया (पक्का ने नहीं पढ़ा था)।",
      line_absent: "आपने चिह्नित किया कि यह बिल पर छपा नहीं है।",
      stage_queued: "कतार में प्रतीक्षा",
      stage_starting: "शुरू हो रहा है",
      stage_preparing: "शुरू हो रहा है",
      stage_reading_schema: "फ़ील्ड का पहला पठन",
      stage_reading_layout: "पूरे पेज का दूसरा पठन",
      stage_reading_lower: "निचला हिस्सा फिर से पढ़ा जा रहा है",
      stage_rereading_crops: "संदिग्ध फ़ील्ड को पास से देखा जा रहा है",
      stage_finalizing: "पूरा हो रहा है",
      flag_ocr_missing_short: "एक OCR इंजन नहीं चला",
      flag_ocr_missing_body: "इस पेज पर दो में से एक OCR इंजन नहीं चला, इसलिए इसकी जांच मूल्यांकन जैसी नहीं हुई।",
      flag_no_source_short: "मिलान के लिए कुछ नहीं",
      flag_no_source_body: "इस पेज पर न दूसरे पठन को और न OCR को पाठ मिला, इसलिए कुछ भी स्वतः स्वीकृत नहीं किया गया।",
      flag_small_short: "तस्वीर बहुत छोटी है",
      flag_small_body: "यह तस्वीर पढ़ने के लिए बहुत छोटी है। पक्का ने मॉडल से नहीं पूछा। बड़ी तस्वीर अपलोड करें।",
      flag_reading_short: "पठन अधूरा",
      flag_notice_heading: "पेज सूचना",
      flag_not_purchase_short: "खरीद बिल नहीं",
      flag_not_purchase_heading: "यह खरीद बिल नहीं लगता — कुछ भी स्वतः स्वीकृत नहीं किया गया",
      flag_not_purchase_seen: "यह पेज किसी अन्य दस्तावेज़ (जैसे क्रेडिट/डेबिट नोट, प्रोफ़ॉर्मा, कोटेशन, डिलीवरी चालान, परचेज ऑर्डर, रसीद वाउचर, खाता विवरण या रद्द बिल) जैसा दिखता है।",
      flag_not_purchase_why: "जीएसटी खरीद एक्सपोर्ट में केवल खरीद बिल शामिल होने चाहिए, इसलिए इस पेज का कोई मान स्वतः स्वीकृत नहीं किया गया।",
      flag_not_purchase_do: "आप क्या कर सकते हैं: इस पेज को छोड़ दें और सही खरीद बिल अपलोड करें, या यदि यह वास्तव में खरीद बिल है तो नीचे हाथ से पुष्टि या संपादन करें।",
      flag_several_short: "एक पेज पर कई दस्तावेज़",
      flag_several_heading: "इस पेज पर एक से अधिक बिल दिखते हैं — कुछ भी स्वतः स्वीकृत नहीं",
      flag_several_seen: "इस पेज पर एक से अधिक बिल दिखाई देते हैं (एक ही बिल में एक बार आने वाले विवरण एक से अधिक बार मिले हैं)।",
      flag_several_why: "यह निश्चित नहीं है कि कौन सा मान किस बिल का है, इसलिए कुछ भी स्वतः स्वीकृत नहीं किया गया।",
      flag_several_do: "आप क्या कर सकते हैं: प्रत्येक बिल को अलग पेज पर स्कैन या फ़ोटो करके फिर से अपलोड करें, या नीचे हाथ से पुष्टि करें।",
      flag_turned_short: "पेज घूमा हुआ",
      flag_turned_side_body: "यह पेज बगल की ओर घूमा हुआ था। पक्का ने पढ़ने के लिए इसे सीधा किया; बॉक्स मूल पेज पर दिखाए गए हैं।",
      flag_turned_180_body: "यह पेज उल्टा था। पक्का ने पढ़ने के लिए इसे सीधा किया; बॉक्स मूल पेज पर दिखाए गए हैं।",
      flag_instruction_short: "निर्देश जैसा पाठ",
      flag_instruction_body: "इस बिल पर सॉफ़्टवेयर को निर्देश देने जैसा पाठ है। उसे माना नहीं जाता। जिस फ़ील्ड को वह बदल सकता है वह आपकी जांच में आता है, जब तक उस पाठ को ढककर दोबारा देखने पर मान की पुष्टि न हो।",
      flag_truncated_body: "इस पेज पर मॉडल का पाठ बीच में कट गया था। कृपया चिह्नित मान बिल से मिलाएं।",
      flag_malformed_body: "प्रारंभिक संरचनात्मक पठन सही नहीं था। संबंधित फ़ील्ड जांच के लिए रोके गए हैं।",
      flag_no_witness_body: "किसी OCR इंजन को इस पेज पर पाठ नहीं मिला, इसलिए मानों का मिलान नहीं हो सका।",
      source_accepted_by_pakka: "पक्का द्वारा स्वीकृत",
      source_confirmed_by_person: "व्यक्ति द्वारा पुष्ट",
      source_corrected_by_person: "व्यक्ति द्वारा संशोधित",
      source_abstained: "मान नहीं पढ़ा गया",
      source_marked_not_on_bill: "बिल पर नहीं चिह्नित",
      source_unreviewed: "जांच शेष",
      field_names: {
        supplier_name: "आपूर्तिकर्ता का नाम",
        supplier_gstin: "आपूर्तिकर्ता GSTIN",
        buyer_gstin: "खरीदार GSTIN",
        invoice_no: "इनवॉइस संख्या",
        invoice_date: "इनवॉइस तिथि",
        place_of_supply: "आपूर्ति का स्थान",
        taxable_value: "कर योग्य मूल्य",
        cgst: "CGST",
        sgst: "SGST",
        igst: "IGST",
        total: "कुल राशि",
        amount_in_words: "शब्दों में राशि",
      },
    },
  };

  // ---------- Application State ----------
  const isStaticMode = typeof window.PAKKA_STATIC_DATA === "object" && window.PAKKA_STATIC_DATA !== null;

  const state = {
    lang: "en",
    view: "inbox", // "inbox" | "review" | "export"
    filter: "all", // "all" | "review" | "ready"
    serverState: {
      mode: isStaticMode ? "static" : "demo",
      can_upload: false,
      any_simulated: false,
      real_demo_output: false,
      queue_active: false,
      policy_kind: "",
      policy_state: "",
      policy_note: "",
      policy_technical: "",
      ocr_engines: [],
      ocr_warning: "",
      only_proven: false,
      only_proven_available: false,
      only_proven_locked: true,
      only_proven_code: "",
      bills: [],
    },
    activeBillId: null,
    selectedFieldName: null,
    editingFieldName: null,
    showAcceptedBoxes: true,
    acceptExpanded: false,
    abstainExpanded: false,
    zoomMode: "fit", // "fit" | "custom"
    zoomScale: 1.0,
    mobilePane: "fields",
    selectedExportIds: new Set(),
    exportSelectionInitialized: false,
    pendingExportFormat: null,
    pollTimer: null,
    loadedImageBillId: null,
  };

  // ---------- Helpers ----------
  function t(key) {
    return (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
  }

  // Fills {name} places in a translated sentence
  function tf(key, values) {
    return t(key).replace(/\{(\w+)\}/g, (whole, name) => (name in values ? String(values[name]) : whole));
  }

  // A text for a code from the server, or the server's own English text when the code is unknown here
  function coded(prefix, code, fallback) {
    const key = prefix + code;
    return code && I18N.en[key] ? t(key) : fallback || "";
  }

  function versionText(release, kind, fallback) {
    const name = coded("version_", kind, "");
    return name ? (release === 2 ? t("release_2") + " " : "") + name : fallback || "";
  }

  // Version 2, stored bills only: what the two models read first, where they differ
  function firstReadsLine(f) {
    const bill = getActiveBill();
    const original = bill && bill.meta && bill.meta.original_reads;
    if (!original || !(f.name in original)) return null;
    const quoted = (v) => (v ? "“" + v + "”" : t("first_reads_none"));
    return el(
      "div",
      { class: "provenance-line", "data-first-reads": f.name },
      tf("first_reads", { original: quoted(original[f.name]), adapted: quoted(f.read_a) })
    );
  }

  function progressText(b) {
    return coded("stage_", b.progress_stage, b.progress_message);
  }

  // Lines about a person's own action are interface text, so they are translated; reasons from Pakka are not
  function statusLine(f) {
    if (f.human_action === "confirm") return t("line_confirmed");
    if (f.human_action === "correct") return f.value ? tf("line_corrected", { v: f.value }) : t("line_entered");
    if (f.human_action === "not_on_bill") return t("line_absent");
    return f.status_line;
  }

  function flagShort(flags) {
    const has = (fl) => flags.includes(fl);
    if (has("not_a_purchase_bill")) return t("flag_not_purchase_short");
    if (has("several_documents")) return t("flag_several_short");
    if (has("image_too_small")) return t("flag_small_short");
    if (has("no_second_source")) return t("flag_no_source_short");
    if (has("instruction_like_text")) return t("flag_instruction_short");
    if (flags.some((fl) => fl.indexOf("page_turned_") === 0)) return t("flag_turned_short");
    if (has("ocr_missing") || has("no_witness")) return t("flag_ocr_missing_short");
    if (flags.some((fl) => /^(first|second)_read_/.test(fl))) return t("flag_reading_short");
    return flags[0].replace(/_/g, " ");
  }

  function fieldLabel(name) {
    const map = (I18N[state.lang] && I18N[state.lang].field_names) || I18N.en.field_names;
    return map[name] || name.replace(/_/g, " ");
  }

  function sourceLabel(src) {
    return t("source_" + src) || src;
  }

  function el(tag, attrs, textValue) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === undefined || v === null) continue;
        if (k === "class") node.className = v;
        else if (k === "hidden") node.hidden = Boolean(v);
        else node.setAttribute(k, String(v));
      }
    }
    if (textValue !== undefined && textValue !== null) {
      node.textContent = String(textValue);
    }
    return node;
  }

  function iconSpan(iconKey) {
    const span = document.createElement("span");
    span.className = "icon-wrap";
    span.setAttribute("aria-hidden", "true");
    span.style.display = "inline-flex";
    span.style.alignItems = "center";
    span.innerHTML = ICONS[iconKey] || "";
    return span;
  }

  function makePill(kind, iconKey, labelText) {
    const pill = el("span", { class: "status-pill pill-" + kind });
    pill.appendChild(iconSpan(iconKey));
    pill.appendChild(document.createTextNode(labelText));
    return pill;
  }

  function showToast(message, isError) {
    const region = document.getElementById("toast-region");
    region.textContent = "";
    const box = el("div", { class: isError ? "toast toast-error" : "toast" });
    box.appendChild(el("span", null, message));
    const closeBtn = el("button", { type: "button", class: "btn btn-quiet btn-xs", "aria-label": "Dismiss" }, "×");
    closeBtn.addEventListener("click", () => {
      region.textContent = "";
    });
    box.appendChild(closeBtn);
    region.appendChild(box);
  }

  // A message belongs to the moment it was shown in, not to the next screen or language
  function clearToast() {
    document.getElementById("toast-region").textContent = "";
  }

  function getBillById(billId) {
    return state.serverState.bills.find((b) => b.bill_id === billId) || null;
  }

  function getActiveBill() {
    return getBillById(state.activeBillId);
  }

  // ---------- Static-mode local recomputation ----------
  function recomputeStaticBill(bill) {
    const counts = {
      total: bill.fields.length,
      accepted: 0,
      abstained: 0,
      open_review: 0,
      confirmed: 0,
      corrected: 0,
      marked_not_on_bill: 0,
    };
    const byName = {};
    for (const f of bill.fields) {
      byName[f.name] = f;
      if (f.source === "accepted_by_pakka") counts.accepted += 1;
      else if (f.source === "abstained") counts.abstained += 1;
      else if (f.source === "unreviewed") counts.open_review += 1;
      else if (f.source === "confirmed_by_person") counts.confirmed += 1;
      else if (f.source === "corrected_by_person") counts.corrected += 1;
      else if (f.source === "marked_not_on_bill") counts.marked_not_on_bill += 1;
    }
    bill.counts = counts;
    bill.is_finished = bill.processing_state === "done" && counts.open_review === 0;
    bill.summary = {
      supplier_name: byName.supplier_name ? byName.supplier_name.effective_value : null,
      invoice_no: byName.invoice_no ? byName.invoice_no.effective_value : null,
      invoice_date: byName.invoice_date ? byName.invoice_date.effective_value : null,
      total: byName.total ? byName.total.effective_value : null,
    };
  }

  function applyStaticFieldAction(billId, fieldName, action, value) {
    const bill = getBillById(billId);
    if (!bill) throw new Error("Bill not found");
    const f = bill.fields.find((item) => item.name === fieldName);
    if (!f) throw new Error("Field not found");

    if (action === "reset") {
      f.human_action = null;
      if (f.status === "accept") {
        f.effective_value = f.value;
        f.source = "accepted_by_pakka";
        f.is_open = false;
        f.status_line = f.reasons && f.reasons.length ? f.reasons.slice(0, 3).map((r) => r.replace(/\.$/, "")).join("; ") + "." : "Accepted by Pakka.";
      } else if (f.status === "abstain") {
        f.effective_value = null;
        f.source = "abstained";
        f.is_open = false;
        f.status_line = f.reasons && f.reasons.length ? f.reasons[0] : "Not printed on this bill, or could not be read.";
      } else {
        f.effective_value = f.value;
        f.source = "unreviewed";
        f.is_open = true;
        f.status_line = f.reasons && f.reasons.length ? f.reasons[0] : "Needs your check.";
      }
      if (f.reading_source === "person") {
        f.provenance_line = null;
        f.reading_source = f.value !== null ? "first_read" : null;
      }
    } else if (action === "confirm") {
      f.human_action = "confirm";
      f.effective_value = f.value;
      f.source = "confirmed_by_person";
      f.is_open = false;
      f.status_line = "Confirmed by you from Pakka's reading.";
    } else if (action === "not_on_bill") {
      f.human_action = "not_on_bill";
      f.effective_value = null;
      f.source = "marked_not_on_bill";
      f.is_open = false;
      f.status_line = "Marked by you as not printed on this bill.";
    } else if (action === "correct") {
      const cleaned = String(value || "").trim();
      if (!cleaned) throw new Error("Corrected value cannot be empty.");
      f.human_action = "correct";
      f.effective_value = cleaned;
      f.source = "corrected_by_person";
      f.is_open = false;
      f.status_line = f.value ? "Corrected by you (was '" + f.value + "')." : "Entered by you (not read by Pakka).";
      f.provenance_line = f.value ? "Entered by you (replaced '" + f.value + "')." : "Entered by you (was not read).";
      f.reading_source = "person";
    }
    recomputeStaticBill(bill);
    return bill;
  }

  function csvCell(val) {
    const s = val === null || val === undefined ? "" : String(val);
    if (/[",\r\n]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
    return s;
  }

  function buildClientCsv(bills) {
    const rows = [
      ["doc_id", "display_name", "export_state", "field", "value", "source", "pakka_status", "pakka_value", "flags"].join(","),
    ];
    for (const b of bills) {
      const exportState = b.is_finished ? "finished" : "exported_with_open_fields";
      const flagsStr = (b.flags || []).join(";");
      for (const f of b.fields) {
        rows.push(
          [
            b.doc_id,
            b.display_name,
            exportState,
            f.name,
            f.effective_value === null ? "" : f.effective_value,
            f.source,
            f.status,
            f.value === null ? "" : f.value,
            flagsStr,
          ]
            .map(csvCell)
            .join(",")
        );
      }
    }
    return rows.join("\n") + "\n";
  }

  function buildClientJson(bills) {
    return JSON.stringify(
      {
        exported_at: new Date().toISOString(),
        simulated: bills.some((b) => b.simulated),
        bill_count: bills.length,
        bills: bills.map((b) => {
          const fieldsMap = {};
          for (const f of b.fields) {
            fieldsMap[f.name] = {
              value: f.effective_value,
              source: f.source,
              pakka_status: f.status,
              pakka_value: f.value,
            };
          }
          return {
            bill_id: b.bill_id,
            doc_id: b.doc_id,
            display_name: b.display_name,
            export_state: b.is_finished ? "finished" : "exported_with_open_fields",
            open_fields_count: b.counts.open_review,
            flags: b.flags || [],
            version: b.policy_label || "",
            version_technical: b.policy || "",
            fields: fieldsMap,
          };
        }),
      },
      null,
      2
    ) + "\n";
  }

  function triggerDownload(content, filename, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // ---------- API Layer ----------
  async function fetchState() {
    if (isStaticMode) {
      if (!state.serverState.bills.length) {
        state.serverState = JSON.parse(JSON.stringify(window.PAKKA_STATIC_DATA));
      }
      syncExportSelection();
      renderAll();
      return;
    }

    const res = await fetch("/api/state", { cache: "no-store" });
    if (!res.ok) throw new Error("Could not load Pakka state.");
    state.serverState = await res.json();
    syncExportSelection();
    renderAll();
    schedulePolling();
  }

  function schedulePolling() {
    if (state.pollTimer) {
      clearTimeout(state.pollTimer);
      state.pollTimer = null;
    }
    if (!isStaticMode && state.serverState.queue_active) {
      state.pollTimer = setTimeout(() => {
        fetchState().catch(() => {});
      }, 1200);
    }
  }

  function syncExportSelection() {
    const doneBills = state.serverState.bills.filter((b) => b.processing_state === "done");
    const doneIds = new Set(doneBills.map((b) => b.bill_id));
    for (const id of Array.from(state.selectedExportIds)) {
      if (!doneIds.has(id)) state.selectedExportIds.delete(id);
    }
    if (!state.exportSelectionInitialized && doneBills.length > 0) {
      for (const b of doneBills) {
        if (b.is_finished) state.selectedExportIds.add(b.bill_id);
      }
      state.exportSelectionInitialized = true;
    }
  }

  async function saveFieldAction(billId, fieldName, action, value, advanceAfter) {
    let updatedBill;
    if (isStaticMode) {
      updatedBill = applyStaticFieldAction(billId, fieldName, action, value);
    } else {
      const res = await fetch(
        "/api/bills/" + encodeURIComponent(billId) + "/fields/" + encodeURIComponent(fieldName),
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action, value: value === undefined ? null : value }),
        }
      );
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        showToast(err.detail || "Could not update field.", true);
        return;
      }
      updatedBill = await res.json();
      const idx = state.serverState.bills.findIndex((b) => b.bill_id === billId);
      if (idx >= 0) state.serverState.bills[idx] = updatedBill;
    }

    if (updatedBill.is_finished) {
      state.selectedExportIds.add(updatedBill.bill_id);
    }

    state.editingFieldName = null;
    if (advanceAfter) {
      const nextOpen = updatedBill.fields.find((f) => f.is_open);
      state.selectedFieldName = nextOpen ? nextOpen.name : fieldName;
    }
    renderAll();
    if (state.view === "review") {
      focusSelectedBoxAndCard(false);
    }
  }

  async function uploadFiles(fileList) {
    const feedback = document.getElementById("upload-feedback");
    feedback.hidden = true;
    feedback.classList.remove("is-info");

    if (!fileList || !fileList.length) return;
    if (isStaticMode || !state.serverState.can_upload) {
      feedback.textContent = t(isStaticMode ? "upload_static_refused" : "upload_demo_refused");
      feedback.classList.add("is-info");
      feedback.hidden = false;
      return;
    }

    const fd = new FormData();
    for (const file of fileList) {
      fd.append("files", file, file.name);
    }

    try {
      const res = await fetch("/api/bills/upload", { method: "POST", body: fd });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        feedback.textContent = data.detail || "Upload failed.";
        feedback.hidden = false;
        return;
      }
      if (data.errors && data.errors.length) {
        const msgs = data.errors.map((e) => e.filename + ": " + e.error).join(" · ");
        feedback.textContent = msgs;
        feedback.hidden = false;
      } else if (data.created && data.created.length) {
        const multiPdf = data.created.some((c) => c.page_count && c.page_count > 1);
        const msg = tf(multiPdf ? "toast_split" : "toast_queued", { n: data.created.length });
        showToast(msg, false);
      }
      await fetchState();
    } catch (_err) {
      feedback.textContent = t("toast_no_server");
      feedback.hidden = false;
    }
  }

  async function performExport(format, confirmOpenFields) {
    const selectedBills = state.serverState.bills.filter(
      (b) => b.processing_state === "done" && state.selectedExportIds.has(b.bill_id)
    );
    if (!selectedBills.length) {
      showToast(t("toast_pick"), true);
      return;
    }

    const openBills = selectedBills.filter((b) => !b.is_finished);
    if (openBills.length > 0 && !confirmOpenFields) {
      openConfirmModal(format, openBills);
      return;
    }

    if (isStaticMode) {
      if (format === "csv") {
        triggerDownload(buildClientCsv(selectedBills), "pakka-export.csv", "text/csv;charset=utf-8");
      } else {
        triggerDownload(buildClientJson(selectedBills), "pakka-export.json", "application/json;charset=utf-8");
      }
      showToast(tf("toast_downloaded", { fmt: format.toUpperCase(), n: selectedBills.length }), false);
      return;
    }

    const res = await fetch("/api/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        bill_ids: selectedBills.map((b) => b.bill_id),
        format,
        confirm_open_fields: Boolean(confirmOpenFields),
      }),
    });

    if (res.status === 409) {
      const data = await res.json().catch(() => ({}));
      openConfirmModal(
        format,
        (data.open_bills || []).map((ob) => ({
          display_name: ob.display_name,
          counts: { open_review: ob.open_fields },
        }))
      );
      return;
    }

    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      showToast(data.detail || "Export failed.", true);
      return;
    }

    const text = await res.text();
    const filename = format === "csv" ? "pakka-export.csv" : "pakka-export.json";
    const mime = format === "csv" ? "text/csv;charset=utf-8" : "application/json;charset=utf-8";
    triggerDownload(text, filename, mime);
    showToast(tf("toast_downloaded", { fmt: format.toUpperCase(), n: selectedBills.length }), false);
  }

  function openConfirmModal(format, openBills) {
    state.pendingExportFormat = format;
    const modal = document.getElementById("open-confirm-modal");
    const desc = document.getElementById("modal-open-desc");
    const list = document.getElementById("modal-open-list");

    const totalOpen = openBills.reduce((acc, b) => acc + (b.counts ? b.counts.open_review : 0), 0);
    desc.textContent = tf("modal_desc", { b: openBills.length, n: totalOpen });
    list.textContent = "";
    for (const b of openBills) {
      const li = el(
        "li",
        null,
        (b.summary && b.summary.supplier_name ? b.summary.supplier_name : b.display_name) +
          " (" +
          tf("n_open", { n: b.counts ? b.counts.open_review : 0 }) +
          ")"
      );
      list.appendChild(li);
    }
    modal.hidden = false;
    document.getElementById("modal-cancel").focus();
  }

  function closeConfirmModal() {
    state.pendingExportFormat = null;
    document.getElementById("open-confirm-modal").hidden = true;
  }

  // ---------- Rendering ----------
  function applyStaticI18n() {
    document.documentElement.lang = state.lang;
    const nodes = document.querySelectorAll("[data-i18n]");
    for (const node of nodes) {
      const key = node.getAttribute("data-i18n");
      if (key) node.textContent = t(key);
    }
    document.getElementById("simulated-banner-title").textContent = t("simulated_title");
    document.getElementById("lang-en").classList.toggle("is-active", state.lang === "en");
    document.getElementById("lang-en").setAttribute("aria-pressed", String(state.lang === "en"));
    document.getElementById("lang-hi").classList.toggle("is-active", state.lang === "hi");
    document.getElementById("lang-hi").setAttribute("aria-pressed", String(state.lang === "hi"));
  }

  function renderTopBar() {
    const bills = state.serverState.bills;
    const totalOpenFields = bills.reduce((sum, b) => sum + (b.counts ? b.counts.open_review : 0), 0);
    const readyBills = bills.filter((b) => b.is_finished).length;

    document.getElementById("nav-inbox-count").textContent = String(bills.length);
    const reviewCountEl = document.getElementById("nav-review-count");
    reviewCountEl.textContent = String(totalOpenFields);
    reviewCountEl.hidden = totalOpenFields === 0;
    document.getElementById("nav-export-count").textContent = String(readyBills);

    for (const btn of document.querySelectorAll(".nav-tab")) {
      btn.classList.toggle("is-active", btn.getAttribute("data-view") === state.view);
    }

    const showSim = Boolean(state.serverState.any_simulated);
    const showRealDemo = !showSim && Boolean(state.serverState.real_demo_output);
    document.getElementById("simulated-banner").hidden = !showSim;
    const realBanner = document.getElementById("real-demo-banner");
    if (realBanner) {
      realBanner.hidden = !showRealDemo;
      if (showRealDemo) {
        const titleEl = document.getElementById("real-demo-banner-title");
        if (titleEl) titleEl.textContent = t("real_demo_title");
        const detailEl = document.getElementById("real-demo-policy-detail");
        if (detailEl) {
          // In demo mode the line below already names the version; live, that line is about new bills
          const s = state.serverState;
          detailEl.textContent = t("real_demo_dev") + (s.can_upload
            ? " " + t("real_demo_policy_prefix") + " " + versionText(s.stored_release, s.stored_kind, s.stored_note)
            : "");
        }
      }
    }
    const host = state.serverState.remote_host;
    document.querySelector("#local-pill span").textContent = host
      ? tf("remote_notice_short", { host })
      : t(isStaticMode ? "static_notice_short" : "local_notice_short");
    renderPolicyStrip();
  }

  function renderPolicyStrip() {
    const s = state.serverState;
    const noteEl = document.getElementById("policy-note-text");
    const stateEl = document.getElementById("version-state-pill");
    const ocrPillEl = document.getElementById("ocr-engines-pill");
    const toggleEl = document.getElementById("toggle-only-proven");
    const alertsWrap = document.getElementById("policy-alerts");
    const ocrWarnEl = document.getElementById("ocr-warning-banner");
    const provenNoteEl = document.getElementById("only-proven-note");
    const switchEl = document.getElementById("proven-switch");
    const reasonEl = document.getElementById("only-proven-reason");

    noteEl.textContent = versionText(s.policy_release, s.policy_kind, s.policy_note) || "—";
    noteEl.title = s.policy_technical || "";

    const stateText = coded("state_", s.policy_state, s.calibration_note);
    // Figures of the test, where this very version was tested; otherwise one word about its state
    const m = s.measured;
    const measuredEl = document.getElementById("version-measured");
    measuredEl.hidden = !m;
    measuredEl.textContent = m
      ? tf("measured_line", m) + (m.proven_accepted ? " " + tf("measured_proven", m) : "")
      : "";
    stateEl.hidden = !stateText || (Boolean(m) && s.policy_state === "certified");
    stateEl.textContent = stateText;
    stateEl.className = "status-pill " + (s.policy_state === "certified" ? "pill-ok" : "pill-warn");

    const engines = Array.isArray(s.ocr_engines) ? s.ocr_engines : [];
    if (engines.length > 0) {
      ocrPillEl.hidden = false;
      ocrPillEl.className = s.ocr_warning ? "status-pill pill-warn" : "status-pill pill-abstain";
      ocrPillEl.textContent = "OCR: " + engines.join(" + ");
    } else {
      ocrPillEl.hidden = true;
    }

    // The switch shows how bills are decided. It can be moved only where moving it changes something.
    const locked = Boolean(s.only_proven_locked);
    switchEl.hidden = !s.only_proven_available;
    switchEl.classList.toggle("is-locked", locked);
    toggleEl.checked = Boolean(s.only_proven);
    toggleEl.disabled = locked;
    reasonEl.hidden = !s.only_proven_available || !locked;
    reasonEl.textContent = locked ? coded("switch_", s.only_proven_code, s.only_proven_note) : "";

    const hasOcrWarn = Boolean(s.ocr_warning);
    ocrWarnEl.hidden = !hasOcrWarn;
    ocrWarnEl.textContent = s.ocr_warning || "";

    const showProvenNote = !locked && Boolean(s.only_proven);
    provenNoteEl.hidden = !showProvenNote;
    provenNoteEl.textContent = showProvenNote ? coded("switch_", s.only_proven_code, s.only_proven_note) : "";

    alertsWrap.hidden = !hasOcrWarn && !showProvenNote;
  }

  async function toggleOnlyProven(checked) {
    try {
      const res = await fetch("/api/settings/policy", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ only_proven: Boolean(checked) }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        showToast(err.detail || "Could not change the switch.", true);
        renderPolicyStrip();
        return;
      }
      Object.assign(state.serverState, await res.json());
      renderPolicyStrip();
    } catch (_err) {
      showToast(t("toast_no_server"), true);
      renderPolicyStrip();
    }
  }

  function renderInbox() {
    const bills = state.serverState.bills;
    const doneBills = bills.filter((b) => b.processing_state === "done");

    let totalFields = 0;
    let handledFields = 0;
    let openFields = 0;
    let readyCount = 0;
    let needReviewBills = 0;

    for (const b of doneBills) {
      totalFields += b.counts.total;
      openFields += b.counts.open_review;
      handledFields += b.counts.accepted + b.counts.abstained;
      if (b.is_finished) readyCount += 1;
      else needReviewBills += 1;
    }

    const pct = totalFields > 0 ? Math.round((handledFields / totalFields) * 100) : 0;
    document.getElementById("kpi-handled-ratio").textContent = handledFields + " / " + totalFields;
    document.getElementById("kpi-handled-pct").textContent = pct + "%";
    document.getElementById("kpi-handled-sub").textContent = t("kpi_handled_sub");
    document.getElementById("kpi-open-fields").textContent = String(openFields);
    document.getElementById("kpi-open-bills").textContent = tf("kpi_open_bills", { n: needReviewBills });
    document.getElementById("kpi-ready-bills").textContent = readyCount + " / " + bills.length;

    const startBtn = document.getElementById("btn-start-review");
    const startLabel = startBtn.querySelector("span");
    startLabel.textContent = t(openFields > 0 || !doneBills.length ? "btn_start_review" : "btn_review_done");
    startBtn.disabled = !doneBills.length;
    document.querySelector(".kpi-action-note").textContent = t(
      openFields > 0 ? "kpi_action_note" : doneBills.length ? "kpi_export_note" : "kpi_wait_note"
    );

    // Upload box state
    const dropzone = document.getElementById("upload-dropzone");
    const browseBtn = document.getElementById("btn-browse-files");
    const uploadTitle = document.getElementById("upload-title");
    const uploadSub = document.getElementById("upload-sub");
    if (isStaticMode) {
      dropzone.classList.add("is-disabled");
      browseBtn.hidden = true;
      uploadTitle.textContent = t("upload_static_title");
      uploadSub.textContent = t("upload_static_sub");
    } else if (!state.serverState.can_upload) {
      dropzone.classList.add("is-disabled");
      browseBtn.hidden = true;
      uploadTitle.textContent = state.serverState.real_demo_output ? t("upload_real_demo_title") : t("upload_demo_title");
      uploadSub.textContent = t("upload_demo_sub");
    } else {
      dropzone.classList.remove("is-disabled");
      browseBtn.hidden = false;
      uploadTitle.textContent = t("upload_title");
      const host = state.serverState.remote_host;
      uploadSub.textContent = host ? tf("upload_remote_sub", { host }) : t("upload_sub");
    }

    // Counts for filters
    document.getElementById("count-all").textContent = String(bills.length);
    document.getElementById("count-review").textContent = String(
      bills.filter((b) => b.processing_state !== "done" || !b.is_finished).length
    );
    document.getElementById("count-ready").textContent = String(readyCount);

    for (const chip of document.querySelectorAll(".filter-chip")) {
      chip.classList.toggle("is-active", chip.getAttribute("data-filter") === state.filter);
    }

    // Filter bills
    const filtered = bills.filter((b) => {
      if (state.filter === "review") return b.processing_state !== "done" || !b.is_finished;
      if (state.filter === "ready") return b.is_finished;
      return true;
    });

    const tbody = document.getElementById("bill-list-body");
    tbody.textContent = "";
    document.getElementById("inbox-empty").hidden = filtered.length > 0;
    document.querySelector("#inbox-empty p").textContent = t(bills.length ? "inbox_empty" : "inbox_none");

    for (const b of filtered) {
      const tr = document.createElement("tr");
      if (b.processing_state === "done") {
        tr.className = "bill-row-clickable";
        tr.addEventListener("click", () => openBillInReview(b.bill_id));
      }

      // Col 1: Supplier & bill
      const tdBill = document.createElement("td");
      const title = (b.summary && b.summary.supplier_name) || b.display_name;
      tdBill.appendChild(el("div", { class: "bill-primary" }, title));

      const subRow = el("div", { class: "bill-secondary" });
      const parts = [];
      if (b.summary && b.summary.invoice_no) parts.push("#" + b.summary.invoice_no);
      parts.push(b.doc_id);
      subRow.appendChild(el("span", { class: "mono" }, parts.join(" · ")));

      if (b.flags && b.flags.length) {
        const flagTag = el("span", { class: "flag-tag" });
        flagTag.appendChild(iconSpan("shield"));
        flagTag.appendChild(document.createTextNode(flagShort(b.flags)));
        subRow.appendChild(flagTag);
      }
      tdBill.appendChild(subRow);
      tr.appendChild(tdBill);

      // Col 2: Date
      const tdDate = el("td", { class: "tabular" }, (b.summary && b.summary.invoice_date) || "—");
      tr.appendChild(tdDate);

      // Col 3: Total
      const tdTotal = el("td", { class: "num-col" }, (b.summary && b.summary.total) || "—");
      tr.appendChild(tdTotal);

      // Col 4: Status
      const tdStatus = document.createElement("td");
      if (b.processing_state === "queued") {
        tdStatus.appendChild(makePill("abstain", "clock", t("status_queued")));
        if (progressText(b)) tdStatus.appendChild(el("span", { class: "progress-meta" }, progressText(b)));
      } else if (b.processing_state === "processing") {
        tdStatus.appendChild(makePill("accent", "clock", t("status_processing")));
        if (progressText(b)) tdStatus.appendChild(el("span", { class: "progress-meta" }, progressText(b)));
      } else if (b.processing_state === "error") {
        tdStatus.appendChild(makePill("danger", "warn", t("status_error")));
        if (b.error_message) tdStatus.appendChild(el("span", { class: "progress-meta" }, b.error_message));
      } else if (b.counts.open_review > 0) {
        const label = tf("n_to_check", { n: b.counts.open_review });
        tdStatus.appendChild(makePill("warn", "warn", label));
      } else {
        tdStatus.appendChild(makePill("ok", "check", t("status_ready")));
      }
      tr.appendChild(tdStatus);

      // Col 5: Action
      const tdAct = el("td", { class: "action-col" });
      if (b.processing_state === "done") {
        const btn = el(
          "button",
          {
            type: "button",
            class: b.counts.open_review > 0 ? "btn btn-primary btn-sm" : "btn btn-secondary btn-sm",
          },
          b.counts.open_review > 0 ? t("btn_review") : t("btn_inspect")
        );
        btn.addEventListener("click", (ev) => {
          ev.stopPropagation();
          openBillInReview(b.bill_id);
        });
        tdAct.appendChild(btn);
      } else {
        tdAct.appendChild(el("span", { class: "progress-meta" }, "—"));
      }
      tr.appendChild(tdAct);

      tbody.appendChild(tr);
    }
  }

  function renderReviewDesk() {
    const doneBills = state.serverState.bills.filter((b) => b.processing_state === "done");
    document.getElementById("review-split").hidden = !doneBills.length;
    document.querySelector(".mobile-pane-tabs").hidden = !doneBills.length;
    document.getElementById("review-progress-pill").hidden = !doneBills.length;
    if (!doneBills.length) {
      document.getElementById("review-bill-title").textContent = t("review_none");
      document.getElementById("review-bill-sub").textContent = "";
      document.getElementById("review-bill-index").textContent = "0 / 0";
      document.getElementById("btn-prev-bill").disabled = true;
      document.getElementById("btn-next-bill").disabled = true;
      document.getElementById("page-flags-banner").hidden = true;
      return;
    }

    let bill = getActiveBill();
    if (!bill || bill.processing_state !== "done") {
      bill = doneBills.find((b) => !b.is_finished) || doneBills[0];
      state.activeBillId = bill.bill_id;
    }

    // Ensure selected field is valid
    const fieldNames = bill.fields.map((f) => f.name);
    if (!state.selectedFieldName || !fieldNames.includes(state.selectedFieldName)) {
      const firstOpen = bill.fields.find((f) => f.is_open);
      state.selectedFieldName = firstOpen ? firstOpen.name : bill.fields[0].name;
    }

    const billIdx = doneBills.findIndex((b) => b.bill_id === bill.bill_id);
    document.getElementById("review-bill-index").textContent = billIdx + 1 + " / " + doneBills.length;
    document.getElementById("btn-prev-bill").disabled = billIdx <= 0;
    document.getElementById("btn-next-bill").disabled = billIdx >= doneBills.length - 1;

    document.getElementById("review-bill-title").textContent =
      (bill.summary && bill.summary.supplier_name) || bill.display_name;
    const subParts = [];
    if (bill.summary && bill.summary.invoice_no) subParts.push("#" + bill.summary.invoice_no);
    if (bill.summary && bill.summary.invoice_date) subParts.push(bill.summary.invoice_date);
    if (bill.summary && bill.summary.total) subParts.push("INR " + bill.summary.total);
    subParts.push(bill.doc_id);
    if (bill.meta && bill.meta.policy_kind === "strict") subParts.push(t("read_strict_short"));
    document.getElementById("review-bill-sub").textContent = subParts.join(" · ");

    // Progress pill
    const progHost = document.getElementById("review-progress-pill");
    progHost.textContent = "";
    if (bill.counts.open_review > 0) {
      progHost.className = "status-pill pill-warn";
      progHost.appendChild(iconSpan("warn"));
      progHost.appendChild(
        document.createTextNode(tf("n_left", { n: bill.counts.open_review }))
      );
    } else {
      progHost.className = "status-pill pill-ok";
      progHost.appendChild(iconSpan("check"));
      progHost.appendChild(document.createTextNode(t("status_ready")));
    }

    // Page flags notice
    const reviewShell = document.querySelector(".review-shell");
    const flagBanner = document.getElementById("page-flags-banner");
    flagBanner.textContent = "";
    if (bill.flags && bill.flags.length > 0) {
      reviewShell.classList.add("has-flags");
      flagBanner.hidden = false;
      flagBanner.appendChild(iconSpan("shield"));
      const copy = document.createElement("div");
      let detectedKindDetail = null;
      for (const f of bill.fields || []) {
        for (const r of f.reasons || []) {
          if (typeof r === "string" && r.indexOf("The page says that it is ") === 0) {
            detectedKindDetail = r;
            break;
          }
        }
        if (detectedKindDetail) break;
      }

      const hasDedicatedHeading =
        bill.flags.includes("not_a_purchase_bill") || bill.flags.includes("several_documents");
      if (!hasDedicatedHeading) {
        copy.appendChild(el("strong", null, t("flag_notice_heading")));
      }

      for (const fl of bill.flags) {
        const item = el("div", { class: "page-flag-item", "data-page-flag": fl });
        if (fl === "not_a_purchase_bill") {
          item.appendChild(el("strong", null, t("flag_not_purchase_heading")));
          item.appendChild(el("p", null, detectedKindDetail || t("flag_not_purchase_seen")));
          item.appendChild(el("p", null, t("flag_not_purchase_why")));
          item.appendChild(el("p", { class: "page-flag-action" }, t("flag_not_purchase_do")));
        } else if (fl === "several_documents") {
          item.appendChild(el("strong", null, t("flag_several_heading")));
          item.appendChild(el("p", null, t("flag_several_seen")));
          item.appendChild(el("p", null, t("flag_several_why")));
          item.appendChild(el("p", { class: "page-flag-action" }, t("flag_several_do")));
        } else if (fl === "page_turned_180") {
          item.appendChild(el("p", null, t("flag_turned_180_body")));
        } else if (fl === "page_turned_90" || fl === "page_turned_270") {
          item.appendChild(el("p", null, t("flag_turned_side_body")));
        } else if (fl === "instruction_like_text") {
          item.appendChild(el("p", null, t("flag_instruction_body")));
        } else if (fl === "second_read_truncated" || fl === "first_read_truncated") {
          item.appendChild(el("p", null, t("flag_truncated_body")));
        } else if (fl.indexOf("malformed") >= 0) {
          item.appendChild(el("p", null, t("flag_malformed_body")));
        } else if (fl === "no_witness") {
          item.appendChild(el("p", null, t("flag_no_witness_body")));
        } else if (fl === "ocr_missing") {
          item.appendChild(el("p", null, t("flag_ocr_missing_body")));
        } else if (fl === "no_second_source") {
          item.appendChild(el("p", null, t("flag_no_source_body")));
        } else if (fl === "image_too_small") {
          item.appendChild(el("p", null, t("flag_small_body")));
        } else {
          item.appendChild(el("p", null, fl));
        }
        copy.appendChild(item);
      }
      flagBanner.appendChild(copy);
    } else {
      reviewShell.classList.remove("has-flags");
      flagBanner.hidden = true;
    }

    // Mobile tabs
    const split = document.getElementById("review-split");
    split.setAttribute("data-mobile-pane", state.mobilePane);
    document.getElementById("mobile-tab-fields").classList.toggle("is-active", state.mobilePane === "fields");
    document.getElementById("mobile-tab-fields").setAttribute("aria-selected", String(state.mobilePane === "fields"));
    document.getElementById("mobile-tab-image").classList.toggle("is-active", state.mobilePane === "image");
    document.getElementById("mobile-tab-image").setAttribute("aria-selected", String(state.mobilePane === "image"));

    // Load bill image if changed
    const imgEl = document.getElementById("bill-image");
    if (state.loadedImageBillId !== bill.bill_id || imgEl.getAttribute("src") !== bill.image_url) {
      state.loadedImageBillId = bill.bill_id;
      imgEl.onload = () => {
        applyViewerZoom(bill);
        renderBoxes(bill);
        drawAllCrops(bill);
      };
      imgEl.src = bill.image_url;
    } else if (imgEl.complete && imgEl.naturalWidth > 0) {
      applyViewerZoom(bill);
      renderBoxes(bill);
    }

    renderFieldLists(bill);
    if (imgEl.complete && imgEl.naturalWidth > 0) {
      drawAllCrops(bill);
    }
  }

  function applyViewerZoom(bill) {
    const wrap = document.getElementById("viewer-canvas-wrap");
    const stage = document.getElementById("viewer-stage");
    const imgEl = document.getElementById("bill-image");
    const natW = imgEl.naturalWidth || bill.image_width || 1000;
    const availW = Math.max(260, wrap.clientWidth - 28);

    let widthPx;
    if (state.zoomMode === "fit") {
      widthPx = availW;
      state.zoomScale = widthPx / natW;
    } else {
      widthPx = Math.round(natW * state.zoomScale);
    }
    stage.style.width = widthPx + "px";
    document.getElementById("zoom-label").textContent = Math.round(state.zoomScale * 100) + "%";
  }

  function renderBoxes(bill) {
    const overlay = document.getElementById("box-overlay");
    const imgEl = document.getElementById("bill-image");
    overlay.textContent = "";

    const natW = imgEl.naturalWidth || bill.image_width;
    const natH = imgEl.naturalHeight || bill.image_height;
    if (!natW || !natH) return;

    for (const f of bill.fields) {
      if (!f.box || f.box.length !== 4) continue;
      const isReview = f.is_open;
      const isSelected = f.name === state.selectedFieldName;
      if (!isReview && !f.human_action && !isSelected && !state.showAcceptedBoxes) continue;

      const [x0, y0, x1, y1] = f.box;
      const leftPct = (x0 / natW) * 100;
      const topPct = (y0 / natH) * 100;
      const widthPct = ((x1 - x0) / natW) * 100;
      const heightPct = ((y1 - y0) / natH) * 100;

      let cls = "field-box ";
      if (isReview) cls += "field-box-review";
      else if (f.human_action) cls += "field-box-resolved";
      else cls += "field-box-accept";
      if (isSelected) cls += " field-box-selected";

      const btn = el("button", {
        type: "button",
        class: cls,
        "data-box-field": f.name,
        "aria-label": fieldLabel(f.name),
      });
      btn.style.left = leftPct + "%";
      btn.style.top = topPct + "%";
      btn.style.width = Math.max(widthPct, 1.2) + "%";
      btn.style.height = Math.max(heightPct, 1.0) + "%";
      btn.appendChild(el("span", { class: "field-box-tag" }, fieldLabel(f.name)));
      btn.addEventListener("click", () => {
        selectField(f.name, { expandGroup: true, scrollCard: true, scrollBox: false });
      });
      overlay.appendChild(btn);
    }
  }

  function renderFieldLists(bill) {
    const openFields = bill.fields.filter((f) => f.is_open);
    const resolvedFields = bill.fields.filter((f) => !f.is_open && f.human_action !== null);
    const abstainFields = bill.fields.filter((f) => !f.is_open && f.human_action === null && f.status === "abstain");
    const acceptFields = bill.fields.filter((f) => !f.is_open && f.human_action === null && f.status === "accept");

    // 1. Needs your look
    document.getElementById("group-review-count").textContent = String(openFields.length);
    const reviewList = document.getElementById("list-review");
    reviewList.textContent = "";
    document.getElementById("all-clear-card").hidden = openFields.length > 0;

    for (const f of openFields) {
      reviewList.appendChild(buildReviewCard(bill, f));
    }

    // 2. Checked by you
    const groupResolved = document.getElementById("group-resolved");
    groupResolved.hidden = resolvedFields.length === 0;
    document.getElementById("group-resolved-count").textContent = String(resolvedFields.length);
    const resolvedList = document.getElementById("list-resolved");
    resolvedList.textContent = "";
    for (const f of resolvedFields) {
      resolvedList.appendChild(buildCompactRow(bill, f, true));
    }

    // 3. Abstained
    const groupAbstain = document.getElementById("group-abstain");
    groupAbstain.hidden = abstainFields.length === 0;
    document.getElementById("group-abstain-count").textContent = String(abstainFields.length);
    const toggleAbstain = document.getElementById("toggle-abstain");
    toggleAbstain.setAttribute("aria-expanded", String(state.abstainExpanded));
    const abstainList = document.getElementById("list-abstain");
    abstainList.hidden = !state.abstainExpanded;
    abstainList.textContent = "";
    for (const f of abstainFields) {
      abstainList.appendChild(buildCompactRow(bill, f, false));
    }

    // 4. Accepted by Pakka
    document.getElementById("group-accept-count").textContent = String(acceptFields.length);
    const toggleAccept = document.getElementById("toggle-accept");
    toggleAccept.setAttribute("aria-expanded", String(state.acceptExpanded));
    const acceptList = document.getElementById("list-accept");
    acceptList.hidden = !state.acceptExpanded;
    acceptList.textContent = "";
    for (const f of acceptFields) {
      acceptList.appendChild(buildCompactRow(bill, f, false));
    }
  }

  function buildReviewCard(bill, f) {
    const isSelected = f.name === state.selectedFieldName;
    const isEditing = f.name === state.editingFieldName;

    const card = el("article", {
      class: isSelected ? "field-card is-selected" : "field-card",
      "data-field-card": f.name,
      tabindex: "0",
    });

    card.addEventListener("click", (ev) => {
      if (ev.target.closest("button, input")) return;
      selectField(f.name, { expandGroup: false, scrollCard: false, scrollBox: true });
    });

    // Header
    const top = el("div", { class: "field-card-top" });
    top.appendChild(el("span", { class: "field-label" }, fieldLabel(f.name)));
    top.appendChild(makePill("warn", "warn", t("status_review")));
    card.appendChild(top);

    // Enlarged crop
    const cropWrap = el("div", { class: "crop-wrap" });
    if (f.box && f.box.length === 4) {
      const canvas = el("canvas", {
        class: "crop-canvas",
        "data-crop-field": f.name,
        "aria-label": fieldLabel(f.name) + " crop",
      });
      cropWrap.appendChild(canvas);
    } else {
      cropWrap.appendChild(el("div", { class: "crop-empty" }, t("no_crop_box")));
    }
    card.appendChild(cropWrap);

    // Value read
    const valRow = el("div", { class: "value-block" });
    valRow.appendChild(el("span", { class: "value-caption" }, t("value_read_label")));
    const isCodeField = f.name.endsWith("_gstin") || f.name === "invoice_no";
    if (f.value !== null && f.value !== "") {
      valRow.appendChild(
        el("span", { class: "value-text tabular" + (isCodeField ? " mono" : "") }, f.value)
      );
    } else {
      valRow.appendChild(el("span", { class: "value-text value-missing" }, t("no_value_read")));
    }
    card.appendChild(valRow);

    // One-line status explanation & verbatim reasons (never translated)
    const reasons = f.reasons && f.reasons.length ? f.reasons : [];
    const leadMatchesFirstReason = Boolean(f.status_line) && reasons.length > 0 && reasons[0] === f.status_line;
    if (f.status_line && !leadMatchesFirstReason) {
      card.appendChild(el("p", { class: "field-status-line", "data-status-line": f.name }, f.status_line));
    }

    if (reasons.length) {
      const ul = el("ul", { class: "reason-list" });
      reasons.forEach((reason, idx) => {
        const liAttrs = idx === 0 && leadMatchesFirstReason ? { "data-status-line": f.name } : null;
        ul.appendChild(el("li", liAttrs, reason));
      });
      card.appendChild(ul);
    }

    // Reading & confirmation provenance when adopted/corrected
    if (f.provenance_line) {
      card.appendChild(el("div", { class: "provenance-line", "data-provenance-line": f.name }, f.provenance_line));
    }
    const firstReads = firstReadsLine(f);
    if (firstReads) card.appendChild(firstReads);

    // Competing values if present
    if (f.competing && f.competing.length) {
      card.appendChild(el("div", { class: "competing-note" }, t("also_seen") + " " + f.competing.join(", ")));
    }

    // "Did you mean ..." suggestion (never applied automatically, and never shown on held pages)
    const isPageHold =
      Boolean(bill.page_hold) ||
      (bill.flags || []).includes("not_a_purchase_bill") ||
      (bill.flags || []).includes("several_documents");
    if (f.suggestion && !isPageHold) {
      const sugBox = el("div", { class: "suggestion-box", "data-suggestion-box": f.name });
      const copy = el("div", { class: "suggestion-copy" });
      copy.appendChild(document.createTextNode(t("did_you_mean") + " "));
      copy.appendChild(el("span", { class: "suggestion-val" }, f.suggestion));
      copy.appendChild(document.createTextNode("?"));
      sugBox.appendChild(copy);

      const useBtn = el("button", {
        type: "button",
        class: "btn btn-secondary btn-sm",
        "data-action": "apply-suggestion",
      });
      useBtn.appendChild(document.createTextNode(t("btn_use_suggestion") + " "));
      useBtn.appendChild(el("span", { class: "kbd-hint" }, "S"));
      useBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        saveFieldAction(bill.bill_id, f.name, "correct", f.suggestion, true);
      });
      sugBox.appendChild(useBtn);
      card.appendChild(sugBox);
    }

    // Inline editor OR action buttons
    if (isEditing) {
      const form = el("form", { class: "edit-form" });
      const input = el("input", {
        type: "text",
        class: "edit-input" + (isCodeField ? " mono" : ""),
        id: "active-edit-input",
        value: f.effective_value !== null && f.effective_value !== undefined ? f.effective_value : "",
        "aria-label": fieldLabel(f.name),
      });
      form.appendChild(input);

      const editActs = el("div", { class: "edit-actions" });
      const saveBtn = el("button", { type: "submit", class: "btn btn-primary btn-sm" }, t("btn_save"));
      const cancelBtn = el("button", { type: "button", class: "btn btn-secondary btn-sm" }, t("btn_cancel"));
      cancelBtn.addEventListener("click", () => {
        state.editingFieldName = null;
        renderReviewDesk();
      });
      editActs.appendChild(saveBtn);
      editActs.appendChild(cancelBtn);
      form.appendChild(editActs);

      form.addEventListener("submit", (ev) => {
        ev.preventDefault();
        const nextVal = input.value.trim();
        if (!nextVal) {
          showToast(t("toast_empty_value"), true);
          return;
        }
        saveFieldAction(bill.bill_id, f.name, "correct", nextVal, true);
      });
      card.appendChild(form);
    } else {
      const actions = el("div", { class: "card-actions" });

      const confirmBtn = el("button", {
        type: "button",
        class: "btn btn-primary btn-sm",
        "data-action": "confirm",
      });
      if (f.value === null || f.value === "") confirmBtn.disabled = true;
      confirmBtn.appendChild(document.createTextNode(t("btn_confirm") + " "));
      confirmBtn.appendChild(el("span", { class: "kbd-hint" }, "C"));
      confirmBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        saveFieldAction(bill.bill_id, f.name, "confirm", null, true);
      });

      const editBtn = el("button", {
        type: "button",
        class: "btn btn-secondary btn-sm",
        "data-action": "edit",
      });
      editBtn.appendChild(document.createTextNode(t("btn_edit") + " "));
      editBtn.appendChild(el("span", { class: "kbd-hint" }, "E"));
      editBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        openInlineEditor(f.name);
      });

      const absentBtn = el("button", {
        type: "button",
        class: "btn btn-quiet btn-sm",
        "data-action": "not-on-bill",
      });
      absentBtn.appendChild(document.createTextNode(t("btn_not_on_bill") + " "));
      absentBtn.appendChild(el("span", { class: "kbd-hint" }, "X"));
      absentBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        saveFieldAction(bill.bill_id, f.name, "not_on_bill", null, true);
      });

      actions.appendChild(confirmBtn);
      actions.appendChild(editBtn);
      actions.appendChild(absentBtn);

      if (window.innerWidth <= 960 && f.box) {
        const locBtn = el("button", { type: "button", class: "btn btn-quiet btn-xs btn-locate-mobile" }, t("btn_view_on_bill"));
        locBtn.addEventListener("click", (ev) => {
          ev.stopPropagation();
          state.selectedFieldName = f.name;
          state.mobilePane = "image";
          renderReviewDesk();
          focusSelectedBoxAndCard(true);
        });
        actions.appendChild(locBtn);
      }

      card.appendChild(actions);
    }

    return card;
  }

  function buildCompactRow(bill, f, canUndo) {
    const isSelected = f.name === state.selectedFieldName;
    const isEditing = f.name === state.editingFieldName;
    const row = el("div", {
      class: isSelected ? "compact-row is-selected" : "compact-row",
      "data-field-card": f.name,
      tabindex: "0",
    });

    row.addEventListener("click", (ev) => {
      if (ev.target.closest("button, input")) return;
      selectField(f.name, { expandGroup: false, scrollCard: false, scrollBox: true });
    });

    const main = el("div", { class: "compact-row-main" });
    main.appendChild(el("span", { class: "compact-name" }, fieldLabel(f.name)));
    const valStr = f.effective_value !== null && f.effective_value !== "" ? f.effective_value : "—";
    const isCodeField = f.name.endsWith("_gstin") || f.name === "invoice_no";
    main.appendChild(el("span", { class: "compact-val tabular" + (isCodeField ? " mono" : "") }, valStr));
    row.appendChild(main);

    if (f.status_line) {
      row.appendChild(el("div", { class: "compact-status-line", "data-status-line": f.name }, statusLine(f)));
    }
    if (f.reading_source !== "person" && f.provenance_line) {
      row.appendChild(
        el("div", { class: "provenance-line provenance-compact", "data-provenance-line": f.name }, f.provenance_line)
      );
    }
    const firstReads = firstReadsLine(f);
    if (firstReads) row.appendChild(firstReads);

    if (isEditing) {
      const form = el("form", { class: "edit-form" });
      const input = el("input", {
        type: "text",
        class: "edit-input" + (isCodeField ? " mono" : ""),
        id: "active-edit-input",
        value: f.effective_value !== null && f.effective_value !== undefined ? f.effective_value : "",
        "aria-label": fieldLabel(f.name),
      });
      form.appendChild(input);
      const editActs = el("div", { class: "edit-actions" });
      editActs.appendChild(el("button", { type: "submit", class: "btn btn-primary btn-xs" }, t("btn_save")));
      const cancelBtn = el("button", { type: "button", class: "btn btn-secondary btn-xs" }, t("btn_cancel"));
      cancelBtn.addEventListener("click", () => {
        state.editingFieldName = null;
        renderReviewDesk();
      });
      editActs.appendChild(cancelBtn);
      form.appendChild(editActs);
      form.addEventListener("submit", (ev) => {
        ev.preventDefault();
        const nextVal = input.value.trim();
        if (!nextVal) {
          showToast(t("toast_empty_value"), true);
          return;
        }
        saveFieldAction(bill.bill_id, f.name, "correct", nextVal, false);
      });
      row.appendChild(form);
    } else {
      const foot = el("div", { class: "compact-row-foot" });
      if (f.source === "accepted_by_pakka") foot.appendChild(makePill("ok", "check", t("status_accept")));
      else if (f.source === "confirmed_by_person") foot.appendChild(makePill("ok", "check", t("status_confirmed")));
      else if (f.source === "corrected_by_person") foot.appendChild(makePill("accent", "edit", t("status_corrected")));
      else if (f.source === "marked_not_on_bill") foot.appendChild(makePill("abstain", "minus", t("status_marked_absent")));
      else foot.appendChild(makePill("abstain", "minus", t("status_abstain")));

      const acts = el("div", { class: "compact-actions" });
      const editBtn = el("button", { type: "button", class: "btn btn-quiet btn-xs" }, t("btn_edit"));
      editBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        openInlineEditor(f.name);
      });
      acts.appendChild(editBtn);

      if (canUndo) {
        const undoBtn = el("button", { type: "button", class: "btn btn-quiet btn-xs" }, t("btn_undo"));
        undoBtn.addEventListener("click", (ev) => {
          ev.stopPropagation();
          saveFieldAction(bill.bill_id, f.name, "reset", null, false);
        });
        acts.appendChild(undoBtn);
      }
      foot.appendChild(acts);
      row.appendChild(foot);
    }

    return row;
  }

  function drawAllCrops(bill) {
    const imgEl = document.getElementById("bill-image");
    if (!imgEl.complete || !imgEl.naturalWidth) return;
    const natW = imgEl.naturalWidth;
    const natH = imgEl.naturalHeight;

    const canvases = document.querySelectorAll("canvas[data-crop-field]");
    for (const canvas of canvases) {
      const fname = canvas.getAttribute("data-crop-field");
      const f = bill.fields.find((item) => item.name === fname);
      if (!f || !f.box) continue;

      const [bx0, by0, bx1, by1] = f.box;
      const bw = Math.max(10, bx1 - bx0);
      const bh = Math.max(10, by1 - by0);

      // Generous context padding so the nearby label is visible alongside the value
      const padLeft = Math.max(140, Math.round(bw * 0.7));
      const padRight = Math.max(50, Math.round(bw * 0.25));
      const padY = Math.max(36, Math.round(bh * 1.15));

      const sx = Math.max(0, Math.floor(bx0 - padLeft));
      const sy = Math.max(0, Math.floor(by0 - padY));
      const sx1 = Math.min(natW, Math.ceil(bx1 + padRight));
      const sy1 = Math.min(natH, Math.ceil(by1 + padY));
      const sw = Math.max(1, sx1 - sx);
      const sh = Math.max(1, sy1 - sy);

      const targetMaxW = 480;
      const targetMaxH = 140;
      const scale = Math.min(2.0, targetMaxW / sw, targetMaxH / sh);
      const dw = Math.max(120, Math.round(sw * scale));
      const dh = Math.max(48, Math.round(sh * scale));

      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(dw * dpr);
      canvas.height = Math.round(dh * dpr);
      canvas.style.width = dw + "px";
      canvas.style.height = dh + "px";

      const ctx = canvas.getContext("2d");
      ctx.scale(dpr, dpr);
      ctx.fillStyle = "#FFFFFF";
      ctx.fillRect(0, 0, dw, dh);
      ctx.drawImage(imgEl, sx, sy, sw, sh, 0, 0, dw, dh);

      // Subtle highlight frame around the field box inside the crop
      const rx = (bx0 - sx) * (dw / sw);
      const ry = (by0 - sy) * (dh / sh);
      const rw = bw * (dw / sw);
      const rh = bh * (dh / sh);
      ctx.strokeStyle = "#0F6B5E";
      ctx.lineWidth = 2;
      ctx.strokeRect(rx, ry, rw, rh);
    }
  }

  function renderExport() {
    const doneBills = state.serverState.bills.filter((b) => b.processing_state === "done");
    const tbody = document.getElementById("export-bill-list");
    tbody.textContent = "";

    let selectedFinished = 0;
    let selectedOpen = 0;

    for (const b of doneBills) {
      const checked = state.selectedExportIds.has(b.bill_id);
      if (checked) {
        if (b.is_finished) selectedFinished += 1;
        else selectedOpen += 1;
      }

      const tr = document.createElement("tr");

      // Checkbox
      const tdChk = el("td", { class: "check-col" });
      const chk = el("input", {
        type: "checkbox",
        class: "export-checkbox",
        "data-export-bill": b.bill_id,
        "aria-label": "Select " + ((b.summary && b.summary.supplier_name) || b.display_name),
      });
      chk.checked = checked;
      chk.addEventListener("change", () => {
        if (chk.checked) state.selectedExportIds.add(b.bill_id);
        else state.selectedExportIds.delete(b.bill_id);
        renderExport();
      });
      tdChk.appendChild(chk);
      tr.appendChild(tdChk);

      // Bill name
      const tdName = document.createElement("td");
      tdName.appendChild(el("div", { class: "bill-primary" }, (b.summary && b.summary.supplier_name) || b.display_name));
      tdName.appendChild(el("div", { class: "bill-secondary mono" }, b.doc_id));
      tr.appendChild(tdName);

      // Review state
      const tdState = document.createElement("td");
      if (b.is_finished) {
        tdState.appendChild(makePill("ok", "check", t("status_ready")));
      } else {
        tdState.appendChild(makePill("warn", "warn", tf("n_open", { n: b.counts.open_review })));
      }
      tr.appendChild(tdState);

      // Provenance counts
      tr.appendChild(el("td", { class: "num-col" }, String(b.counts.accepted)));
      tr.appendChild(el("td", { class: "num-col" }, String(b.counts.confirmed)));
      tr.appendChild(el("td", { class: "num-col" }, String(b.counts.corrected)));
      tr.appendChild(el("td", { class: "num-col" }, String(b.counts.open_review)));

      tbody.appendChild(tr);
    }

    const totalSelected = selectedFinished + selectedOpen;
    const summaryEl = document.getElementById("export-summary-text");
    if (totalSelected === 0) {
      summaryEl.textContent = t("export_none");
    } else if (selectedOpen === 0) {
      summaryEl.textContent = tf("export_finished", { n: selectedFinished });
    } else {
      summaryEl.textContent = tf("export_mixed", { n: totalSelected, f: selectedFinished, o: selectedOpen });
    }

    // Preview table (first 12 rows of selection)
    const previewBody = document.getElementById("export-preview-body");
    previewBody.textContent = "";
    const selectedBills = doneBills.filter((b) => state.selectedExportIds.has(b.bill_id));
    let shown = 0;
    for (const b of selectedBills) {
      for (const f of b.fields) {
        if (shown >= 12) break;
        const tr = document.createElement("tr");
        tr.appendChild(el("td", { class: "mono" }, b.doc_id));
        tr.appendChild(el("td", null, fieldLabel(f.name)));
        tr.appendChild(el("td", { class: "tabular" }, f.effective_value !== null ? f.effective_value : "—"));
        const tdSrc = document.createElement("td");
        tdSrc.appendChild(el("span", { class: "mono" }, f.source));
        tr.appendChild(tdSrc);
        previewBody.appendChild(tr);
        shown += 1;
      }
      if (shown >= 12) break;
    }
    if (shown === 0) {
      const tr = document.createElement("tr");
      const td = el("td", { colspan: "4", class: "empty-state" }, t("export_pick"));
      tr.appendChild(td);
      previewBody.appendChild(tr);
    }
  }

  function renderAll() {
    applyStaticI18n();
    renderTopBar();

    document.getElementById("view-inbox").hidden = state.view !== "inbox";
    document.getElementById("view-review").hidden = state.view !== "review";
    document.getElementById("view-export").hidden = state.view !== "export";

    if (state.view === "inbox") renderInbox();
    else if (state.view === "review") renderReviewDesk();
    else if (state.view === "export") renderExport();
  }

  // ---------- Navigation & Selection ----------
  function setView(viewName) {
    clearToast();
    state.view = viewName;
    state.editingFieldName = null;
    renderAll();
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  function openBillInReview(billId) {
    const bill = getBillById(billId);
    if (!bill || bill.processing_state !== "done") return;
    clearToast();
    state.activeBillId = billId;
    const firstOpen = bill.fields.find((f) => f.is_open);
    state.selectedFieldName = firstOpen ? firstOpen.name : bill.fields[0].name;
    state.editingFieldName = null;
    state.zoomMode = "fit";
    state.mobilePane = "fields";
    state.view = "review";
    renderAll();
    window.scrollTo({ top: 0, behavior: "instant" });
    const fieldsScroll = document.getElementById("fields-scroll");
    if (fieldsScroll) fieldsScroll.scrollTop = 0;
    focusSelectedBoxAndCard(false);
  }

  function selectField(fieldName, opts) {
    const options = opts || {};
    const bill = getActiveBill();
    if (!bill) return;
    const target = bill.fields.find((f) => f.name === fieldName);
    if (!target) return;

    state.selectedFieldName = fieldName;
    state.editingFieldName = null;
    if (options.expandGroup) {
      if (!target.is_open && target.human_action === null && target.status === "accept") {
        state.acceptExpanded = true;
      }
      if (!target.is_open && target.human_action === null && target.status === "abstain") {
        state.abstainExpanded = true;
      }
    }
    renderReviewDesk();
    focusSelectedBoxAndCard(Boolean(options.scrollBox), Boolean(options.scrollCard));
  }

  function focusSelectedBoxAndCard(scrollBox, scrollCard) {
    if (scrollBox) {
      const box = document.querySelector('[data-box-field="' + CSS.escape(state.selectedFieldName || "") + '"]');
      if (box) box.scrollIntoView({ behavior: "smooth", block: "center", inline: "center" });
    }
    if (scrollCard) {
      const card = document.querySelector('[data-field-card="' + CSS.escape(state.selectedFieldName || "") + '"]');
      if (card) card.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }

  function openInlineEditor(fieldName) {
    state.selectedFieldName = fieldName;
    state.editingFieldName = fieldName;
    renderReviewDesk();
    const inp = document.getElementById("active-edit-input");
    if (inp) {
      inp.focus();
      inp.select();
    }
  }

  function getVisibleNavigableFields(bill) {
    const list = [];
    for (const f of bill.fields) if (f.is_open) list.push(f);
    for (const f of bill.fields) if (!f.is_open && f.human_action !== null) list.push(f);
    if (state.abstainExpanded) {
      for (const f of bill.fields) if (!f.is_open && f.human_action === null && f.status === "abstain") list.push(f);
    }
    if (state.acceptExpanded) {
      for (const f of bill.fields) if (!f.is_open && f.human_action === null && f.status === "accept") list.push(f);
    }
    return list;
  }

  function stepBill(delta) {
    const doneBills = state.serverState.bills.filter((b) => b.processing_state === "done");
    const idx = doneBills.findIndex((b) => b.bill_id === state.activeBillId);
    const nextIdx = idx + delta;
    if (nextIdx >= 0 && nextIdx < doneBills.length) {
      openBillInReview(doneBills[nextIdx].bill_id);
    }
  }

  // ---------- Keyboard Flow (Review Desk) ----------
  function handleKeydown(ev) {
    // Modal Escape
    if (!document.getElementById("open-confirm-modal").hidden) {
      if (ev.key === "Escape") {
        ev.preventDefault();
        closeConfirmModal();
      }
      return;
    }

    if (state.view !== "review") return;

    const tag = (ev.target && ev.target.tagName) || "";
    const inTextInput = tag === "INPUT" || tag === "TEXTAREA";

    if (inTextInput) {
      if (ev.key === "Escape") {
        ev.preventDefault();
        state.editingFieldName = null;
        renderReviewDesk();
      }
      return;
    }

    if (ev.metaKey || ev.ctrlKey || ev.altKey) return;

    const bill = getActiveBill();
    if (!bill) return;

    const key = ev.key;
    const lower = key.toLowerCase();
    const currentField = bill.fields.find((f) => f.name === state.selectedFieldName);

    if (lower === "j" || key === "ArrowDown") {
      ev.preventDefault();
      const nav = getVisibleNavigableFields(bill);
      if (!nav.length) return;
      const i = nav.findIndex((f) => f.name === state.selectedFieldName);
      const next = nav[(i + 1) % nav.length];
      selectField(next.name, { scrollCard: true, scrollBox: true });
      return;
    }

    if (lower === "k" || key === "ArrowUp") {
      ev.preventDefault();
      const nav = getVisibleNavigableFields(bill);
      if (!nav.length) return;
      const i = nav.findIndex((f) => f.name === state.selectedFieldName);
      const prev = nav[(i - 1 + nav.length) % nav.length];
      selectField(prev.name, { scrollCard: true, scrollBox: true });
      return;
    }

    if (lower === "n") {
      ev.preventDefault();
      const open = bill.fields.filter((f) => f.is_open);
      if (!open.length) {
        stepBill(1);
        return;
      }
      const i = open.findIndex((f) => f.name === state.selectedFieldName);
      const next = open[(i + 1) % open.length];
      selectField(next.name, { scrollCard: true, scrollBox: true });
      return;
    }

    if (key === "[") {
      ev.preventDefault();
      stepBill(-1);
      return;
    }
    if (key === "]") {
      ev.preventDefault();
      stepBill(1);
      return;
    }

    if (!currentField) return;

    if (lower === "c" || (key === "Enter" && tag !== "BUTTON")) {
      if (currentField.value !== null && currentField.value !== "") {
        ev.preventDefault();
        saveFieldAction(bill.bill_id, currentField.name, "confirm", null, true);
      }
      return;
    }

    if (lower === "e") {
      ev.preventDefault();
      openInlineEditor(currentField.name);
      return;
    }

    if (lower === "x") {
      ev.preventDefault();
      saveFieldAction(bill.bill_id, currentField.name, "not_on_bill", null, true);
      return;
    }

    if (lower === "s") {
      const isPageHold =
        Boolean(bill.page_hold) ||
        (bill.flags || []).includes("not_a_purchase_bill") ||
        (bill.flags || []).includes("several_documents");
      if (currentField.suggestion && !isPageHold) {
        ev.preventDefault();
        saveFieldAction(bill.bill_id, currentField.name, "correct", currentField.suggestion, true);
      }
      return;
    }
  }

  // ---------- Event Wiring ----------
  function bindEvents() {
    document.getElementById("brand-home").addEventListener("click", () => setView("inbox"));

    for (const btn of document.querySelectorAll(".nav-tab")) {
      btn.addEventListener("click", () => {
        const targetView = btn.getAttribute("data-view");
        if (targetView === "review" && !state.activeBillId) {
          const first =
            state.serverState.bills.find((b) => b.processing_state === "done" && !b.is_finished) ||
            state.serverState.bills.find((b) => b.processing_state === "done");
          if (first) state.activeBillId = first.bill_id;
        }
        setView(targetView);
      });
    }

    document.getElementById("lang-en").addEventListener("click", () => {
      state.lang = "en";
      clearToast();
      renderAll();
    });
    document.getElementById("lang-hi").addEventListener("click", () => {
      state.lang = "hi";
      clearToast();
      renderAll();
    });

    document.getElementById("toggle-only-proven").addEventListener("change", (ev) => {
      toggleOnlyProven(ev.target.checked);
    });

    // Inbox controls
    document.getElementById("btn-start-review").addEventListener("click", () => {
      const next = state.serverState.bills.find((b) => b.processing_state === "done" && !b.is_finished);
      if (next) openBillInReview(next.bill_id);
      else setView("export");
    });

    for (const chip of document.querySelectorAll(".filter-chip")) {
      chip.addEventListener("click", () => {
        state.filter = chip.getAttribute("data-filter");
        renderInbox();
      });
    }

    // Upload dropzone
    const dropzone = document.getElementById("upload-dropzone");
    const fileInput = document.getElementById("file-input");
    const browseBtn = document.getElementById("btn-browse-files");

    browseBtn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      fileInput.click();
    });
    dropzone.addEventListener("click", () => {
      if (state.serverState.can_upload && !isStaticMode) fileInput.click();
    });
    dropzone.addEventListener("keydown", (ev) => {
      if ((ev.key === "Enter" || ev.key === " ") && state.serverState.can_upload && !isStaticMode) {
        ev.preventDefault();
        fileInput.click();
      }
    });
    fileInput.addEventListener("change", () => {
      uploadFiles(fileInput.files);
      fileInput.value = "";
    });
    dropzone.addEventListener("dragover", (ev) => {
      ev.preventDefault();
      if (state.serverState.can_upload && !isStaticMode) dropzone.classList.add("is-dragover");
    });
    dropzone.addEventListener("dragleave", () => {
      dropzone.classList.remove("is-dragover");
    });
    dropzone.addEventListener("drop", (ev) => {
      ev.preventDefault();
      dropzone.classList.remove("is-dragover");
      if (ev.dataTransfer && ev.dataTransfer.files) {
        uploadFiles(ev.dataTransfer.files);
      }
    });

    // Review desk controls
    document.getElementById("btn-back-inbox").addEventListener("click", () => setView("inbox"));
    document.getElementById("btn-prev-bill").addEventListener("click", () => stepBill(-1));
    document.getElementById("btn-next-bill").addEventListener("click", () => stepBill(1));
    document.getElementById("btn-review-to-export").addEventListener("click", () => setView("export"));

    document.getElementById("mobile-tab-fields").addEventListener("click", () => {
      state.mobilePane = "fields";
      renderReviewDesk();
    });
    document.getElementById("mobile-tab-image").addEventListener("click", () => {
      state.mobilePane = "image";
      renderReviewDesk();
    });

    document.getElementById("toggle-accepted-boxes").addEventListener("change", (ev) => {
      state.showAcceptedBoxes = ev.target.checked;
      const bill = getActiveBill();
      if (bill) renderBoxes(bill);
    });

    document.getElementById("btn-zoom-fit").addEventListener("click", () => {
      state.zoomMode = "fit";
      const bill = getActiveBill();
      if (bill) applyViewerZoom(bill);
    });
    document.getElementById("btn-zoom-in").addEventListener("click", () => {
      state.zoomMode = "custom";
      state.zoomScale = Math.min(2.5, state.zoomScale + 0.15);
      const bill = getActiveBill();
      if (bill) applyViewerZoom(bill);
    });
    document.getElementById("btn-zoom-out").addEventListener("click", () => {
      state.zoomMode = "custom";
      state.zoomScale = Math.max(0.3, state.zoomScale - 0.15);
      const bill = getActiveBill();
      if (bill) applyViewerZoom(bill);
    });

    document.getElementById("toggle-accept").addEventListener("click", () => {
      state.acceptExpanded = !state.acceptExpanded;
      renderReviewDesk();
    });
    document.getElementById("toggle-abstain").addEventListener("click", () => {
      state.abstainExpanded = !state.abstainExpanded;
      renderReviewDesk();
    });

    // Export controls
    document.getElementById("btn-export-csv").addEventListener("click", () => performExport("csv", false));
    document.getElementById("btn-export-json").addEventListener("click", () => performExport("json", false));
    document.getElementById("btn-select-finished").addEventListener("click", () => {
      state.selectedExportIds.clear();
      for (const b of state.serverState.bills) {
        if (b.is_finished) state.selectedExportIds.add(b.bill_id);
      }
      renderExport();
    });
    document.getElementById("btn-select-all").addEventListener("click", () => {
      for (const b of state.serverState.bills) {
        if (b.processing_state === "done") state.selectedExportIds.add(b.bill_id);
      }
      renderExport();
    });
    document.getElementById("btn-select-none").addEventListener("click", () => {
      state.selectedExportIds.clear();
      renderExport();
    });

    // Modal controls
    document.getElementById("modal-cancel").addEventListener("click", closeConfirmModal);
    document.getElementById("modal-confirm").addEventListener("click", () => {
      const fmt = state.pendingExportFormat || "csv";
      closeConfirmModal();
      performExport(fmt, true);
    });

    window.addEventListener("resize", () => {
      if (state.view === "review" && state.zoomMode === "fit") {
        const bill = getActiveBill();
        if (bill) applyViewerZoom(bill);
      }
    });

    document.addEventListener("keydown", handleKeydown);
  }

  // ---------- Init ----------
  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    fetchState().catch((err) => {
      showToast(err.message || "Failed to initialize Pakka.", true);
    });
  });
})();
