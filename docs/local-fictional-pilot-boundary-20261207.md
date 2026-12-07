# Local MY STORY AI: single-hero live pilot, separate cast routing QA

At eada8289 the local bridge's require_profile rejects any additional cast before story inference.
The local ComfyUI graph admits one or two reference images per call, independently of this profile gate.
Do not try the six-character story in that bridge or relax the gate for a test.

For the first real pilot, use a fictional description-only profile, one hero, 13 total pages, and existing approved reference artwork. Generate only cover and first two page images. Record local Ollama tag digest, actual ComfyUI weight digests, reviewed graph manifest hash, bound approved input and transformed reference SHA-256, generated output SHA-256, native and post-crop dimensions, and style/continuity review. The reference's 511 px wire limit is not a print-output resolution measurement. Do not spend paid credits or retry uncertain generation.

The added reference-plan module is an isolated QA fixture, not a local bridge integration. It exercises stable synthetic cast IDs over repeated scenes and manifests a third character without exceeding two slots on any page. A solo page may use approved master and angle; a duo uses one master per character in reviewed page order; a three-character page holds rather than silently dropping a character. This does not authorize enrollment, satisfy image continuity, approve the book or trigger inference.
