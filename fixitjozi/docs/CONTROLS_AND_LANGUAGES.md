# Controls and languages

The header now has a rounded, searchable language picker. Other single-choice fields share a consistent popover design. The OTP screen uses six animated slots, and evidence fields use dark drag/drop cards inspired by the supplied references. These are progressively enhanced Django forms using plain JavaScript; no React application or animation dependency was added.

## Language scope

The text interface offers English, Afrikaans, isiZulu, isiXhosa, Sepedi, Sesotho, Setswana, siSwati, Tshivenda, Xitsonga and South African isiNdebele. Names appear in their own language, with English names available in search. Selection posts to Django's CSRF-protected language endpoint, keeps the current destination and stores a language cookie.

South Africa has 12 official languages following the recognition of South African Sign Language in 2023. This implements the requested 11 spoken languages as text; SASL would require signed content and an accessibility review, rather than another text translation. [Government announcement](https://www.gov.za/news/media-statements/minister-zizi-kodwa-south-african-sign-language-being-recognised-official).

There are 599 explicitly marked interface messages. English is the source and covers all 599. Afrikaans, isiZulu, isiXhosa, Sepedi, Sesotho and Setswana cover 515 each, with 84 explicit English fallbacks. siSwati, Tshivenda, Xitsonga and isiNdebele cover 387 each, with 212 fallbacks. Automatic, Light and Dark have draft translations across all ten translated catalogues. New preparation and appearance guidance is marked for translation; it is not counted as translated when English is shown. All catalogues still need fluent-speaker review. Some unmarked explanatory text and Django administration remain English. Resident reports and staff notes retain their original language.

`tools/extract_messages.py` exports the marked source keys. `tools/compile_translations.py` builds the MO files with Python alone. `tools/check_translations.py --write` verifies key coverage, named placeholders and compiled results, then updates [coverage.json](../locale/coverage.json). Restart Django after changing compiled catalogues.

## Interaction and accessibility

- Selectors support arrow keys, Home, End, Enter and Escape. Language search accepts native names, English names and language codes. Escape returns focus to the trigger; outside clicks close the panel. Other selectors support typing a matching prefix.
- Native selects remain the form values. Without JavaScript, the ordinary language selector and Apply button still work. Visible labels, required state and error descriptions are carried to enhanced controls.
- The language change reloads the page. Reporting text drafts are flushed before leaving; restoring a draft remains explicit. Selected photo and audio files must be attached again. The picker explains this when files are present.
- OTP has one real, labelled input with numeric keyboard and `one-time-code` autocomplete. Six decorative slots mirror it. Typing, editing, backspace and whole-code paste work without six separate tab stops. Verify remains explicit; completing the code does not automatically consume an attempt. Invalid server responses have an error state. Success is shown only after the server accepts the code.
- Upload cards show filename, size, validation state, removal and a choose-again action. They say “Ready to send” because files are saved with the form. They do not simulate upload progress or instant network success. Native file fields remain available without JavaScript.
- Animation respects reduced motion. Existing rate limits, expiry, hashed OTP storage, CSRF and server-side evidence validation remain in force.

## Attachment limits

The reference screenshot's PDF/ZIP and six-file examples do not change this civic reporting workflow. Each report accepts up to three JPEG, PNG or WebP pictures, 5 MB each, and an optional voice recording up to two minutes / 10 MB with an editable transcript. The website has no voice-file picker; the compatible API still accepts audio attachments. Repair evidence requires a photo. The server checks actual image/audio content; browser checks give earlier feedback. Saved and newly selected pictures count toward the same three-picture limit. Each gallery picture can be replaced or removed; other saved pictures are retained.

## Review before wider release

Have fluent speakers review translations and complete the documented fallbacks, then test language switching with residents on mobile devices and assistive technology. Check meaning, terminology, focus announcements, OTP autofill on actual phones and whether people distinguish “Ready to send” from a saved report. Automated browser checks cover keyboard editing, paste, error recovery, uploads, language persistence and responsive layouts; they do not replace that evaluation.
