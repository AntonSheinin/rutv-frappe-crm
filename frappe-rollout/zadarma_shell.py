from pathlib import Path


tag = '<script defer src="/assets/crm/rutv-zadarma-v4.js?v=deal-call-1"></script>'
legacy_assets = (
    "rutv-zadarma.js", "rutv-zadarma-v2.js", "rutv-zadarma-v3.js", "rutv-zadarma-v4.js",
    "rutv-zadarma-v4.js?v=mobile-audio-1", "rutv-zadarma-v4.js?v=mobile-audio-2",
    "rutv-zadarma-v4.js?v=mobile-audio-3",
)
for template in map(Path, (
    "apps/crm/frontend/index.html",
    "apps/crm/crm/www/crm.html",
    "apps/crm/crm/public/frontend/index.html",
)):
    original = template.read_text(encoding="utf-8")
    source = original
    for asset in legacy_assets:
        old_tag = f'<script defer src="/assets/crm/{asset}"></script>'
        source = source.replace(old_tag, tag if tag not in source else "")
    if tag not in source:
        if source.count("</body>") != 1:
            raise RuntimeError(f"Expected exactly one CRM shell body in {template}")
        source = source.replace("</body>", f"  {tag}\n</body>")
    if source.count(tag) != 1:
        raise RuntimeError(f"Expected exactly one Zadarma script in {template}")
    if source != original:
        template.write_text(source, encoding="utf-8")

hooks = Path("apps/rutv_crm_pipeline/rutv_crm_pipeline/hooks.py")
source = hooks.read_text(encoding="utf-8")
hook = (
    '\noverride_whitelisted_methods["crm.integrations.api.get_recording_url"] = '
    '"rutv_crm_pipeline.zadarma.get_recording_url"\n'
)
validation = (
    '\ndoc_events.setdefault("CRM Call Log", {})["before_validate"] = '
    '"rutv_crm_pipeline.zadarma.allow_unavailable_number"\n'
)
updated = source + "".join(line for line in (hook, validation) if line not in source)
if updated != source:
    hooks.write_text(updated, encoding="utf-8")
