from tools import site

TOML = """
[build]
  publish = "out"
"""


def fenced(*lines, info="toml"):
    return "```" + info + "\n" + "\n".join(lines) + "\n```"


def build(tmp_path, files, toml=TOML, doc=None, pyproject=None):
    (tmp_path / "netlify.toml").write_text(toml, encoding="utf-8")
    (tmp_path / site.DOC).write_text(
        fenced("publish = out") if doc is None else doc, encoding="utf-8")
    if pyproject is not None:
        (tmp_path / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    for name, body in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return tmp_path


def entries(*names):
    return {f"out/{n}": "<p>" for n in names}


# --- publish directory resolution -------------------------------------------


def test_publish_dir_comes_from_the_config(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"))
    assert site.publish_dir(root) == (root / "out").resolve()


def test_missing_config_is_one_problem(tmp_path):
    assert site.scan(tmp_path) == ["site: netlify.toml is missing — no publish directory to check"]


def test_unparseable_config_names_the_error(tmp_path):
    (tmp_path / "netlify.toml").write_text("[build\n", encoding="utf-8")
    assert "does not parse" in site.scan(tmp_path)[0]


def test_missing_publish_dir_is_reported(tmp_path):
    (tmp_path / "netlify.toml").write_text(TOML, encoding="utf-8")
    assert "does not exist" in site.scan(tmp_path)[0]


def test_escaping_publish_dir_is_refused(tmp_path):
    (tmp_path / "netlify.toml").write_text('[build]\npublish = ".."\n', encoding="utf-8")
    assert "escapes the repository" in site.scan(tmp_path)[0]


# --- reference resolution ----------------------------------------------------


def test_a_literal_reference_resolves(tmp_path):
    files = entries("index.html", "404.html") | {
        "out/a.html": '<a href="b.html">', "out/b.html": "<p>"}
    root = build(tmp_path, files)
    assert site.scan(root) == []


def test_a_missing_reference_is_reported_with_position(tmp_path):
    files = entries("index.html", "404.html") | {"out/a.html": '<a href="gone.html">'}
    root = build(tmp_path, files)
    assert site.scan(root) == ["out/a.html:1: gone.html"]


def test_a_clean_url_resolves_to_the_html_file(tmp_path):
    files = entries("index.html", "404.html") | {
        "out/a.html": '<a href="/about">', "out/about.html": "<p>"}
    root = build(tmp_path, files)
    assert site.scan(root) == []


def test_a_directory_reference_resolves_to_its_index(tmp_path):
    files = entries("index.html", "404.html") | {
        "out/a.html": '<a href="/docs/">', "out/docs/index.html": "<p>"}
    root = build(tmp_path, files)
    assert site.scan(root) == []


def test_a_redirect_target_is_served(tmp_path):
    files = entries("index.html", "404.html") | {"out/a.html": '<a href="/old">'}
    root = build(
        tmp_path, files,
        toml=TOML + '\n[[redirects]]\n  from = "/old"\n  to = "/about"\n')
    assert site.scan(root) == []


def test_a_redirect_glob_covers_its_subtree(tmp_path):
    files = entries("index.html", "404.html") | {"out/a.html": '<a href="/legacy/deep">'}
    root = build(
        tmp_path, files,
        toml=TOML + '\n[[redirects]]\n  from = "/legacy/*"\n  to = "/about"\n')
    assert site.scan(root) == []


def test_a_redirect_does_not_cover_a_relative_ref(tmp_path):
    files = entries("index.html", "404.html") | {"out/a.html": '<a href="old">'}
    root = build(
        tmp_path, files,
        toml=TOML + '\n[[redirects]]\n  from = "/old"\n  to = "/about"\n')
    assert site.scan(root) == ["out/a.html:1: old"]


def test_a_fragment_resolves_against_the_same_page(tmp_path):
    files = entries("index.html", "404.html") | {
        "out/a.html": '<a href="#top">\n<h2 id="top">'}
    root = build(tmp_path, files)
    assert site.scan(root) == []


def test_a_stale_fragment_is_reported(tmp_path):
    files = entries("index.html", "404.html") | {
        "out/a.html": '<a href="#gone">\n<h2 id="top">'}
    root = build(tmp_path, files)
    assert site.scan(root) == ["out/a.html:1: #gone"]


def test_external_schemes_pass_without_network(tmp_path):
    files = entries("index.html", "404.html") | {
        "out/a.html": '<a href="https://x.test">\n<a href="mailto:a@b.test">'}
    root = build(tmp_path, files)
    assert site.scan(root) == []


def test_css_url_is_checked(tmp_path):
    files = entries("index.html", "404.html") | {
        "out/s.css": "body{background:url(missing.png)}"}
    root = build(tmp_path, files)
    assert site.scan(root) == ["out/s.css:1: missing.png"]


def test_config_files_are_not_scanned(tmp_path):
    files = entries("index.html", "404.html") | {"out/_headers": 'href="gone"'}
    root = build(tmp_path, files)
    assert site.scan(root) == []


def test_check_is_quiet_on_success(tmp_path, monkeypatch, capsys):
    files = entries("index.html", "404.html") | {"out/a.html": "<p>"}
    monkeypatch.setattr(site, "ROOT", build(tmp_path, files))
    assert site.main(["--check"]) == 0
    assert capsys.readouterr().out == ""


def test_findings_exit_nonzero(tmp_path, monkeypatch, capsys):
    files = entries("index.html", "404.html") | {"out/a.html": '<a href="x">'}
    monkeypatch.setattr(site, "ROOT", build(tmp_path, files))
    assert site.main([]) == 1
    assert "1 broken reference(s)" in capsys.readouterr().err


def test_a_clean_bare_run_says_so(tmp_path, monkeypatch, capsys):
    files = entries("index.html", "404.html") | {"out/a.html": "<p>"}
    monkeypatch.setattr(site, "ROOT", build(tmp_path, files))
    assert site.main([]) == 0
    assert "every reference resolves" in capsys.readouterr().out


# --- orphans ---------------------------------------------------------------


def test_a_reachable_page_is_not_an_orphan(tmp_path):
    files = {"out/index.html": '<a href="a.html">',
             "out/404.html": "<p>", "out/a.html": "<p>"}
    root = build(tmp_path, files)
    assert site.scan(root, want_orphans=True) == []


def test_an_unlinked_page_is_an_orphan(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html") | {"out/z.html": "<p>"})
    assert site.scan(root, want_orphans=True) == ["orphan: out/z.html"]


def test_an_orphan_that_links_to_a_reachable_page_is_still_an_orphan(tmp_path):
    files = entries("index.html", "404.html") | {
        "out/index.html": '<a href="a.html">',
        "out/a.html": "<p>",
        "out/z.html": '<a href="a.html">'}
    root = build(tmp_path, files)
    assert site.scan(root, want_orphans=True) == ["orphan: out/z.html"]


def test_the_404_page_is_an_entry(tmp_path):
    files = {"out/index.html": "<p>",
             "out/404.html": '<a href="a.html">', "out/a.html": "<p>"}
    root = build(tmp_path, files)
    assert site.scan(root, want_orphans=True) == []


def test_a_redirect_target_is_reachable(tmp_path):
    files = entries("index.html", "404.html") | {"out/about.html": "<p>"}
    root = build(
        tmp_path, files,
        toml=TOML + '\n[[redirects]]\n  from = "/old"\n  to = "/about"\n')
    assert site.scan(root, want_orphans=True) == []


def test_a_cycle_terminates(tmp_path):
    files = entries("index.html", "404.html") | {
        "out/index.html": '<a href="a.html">',
        "out/a.html": '<a href="b.html">',
        "out/b.html": '<a href="a.html">'}
    root = build(tmp_path, files)
    assert site.scan(root, want_orphans=True) == []


def test_a_partial_is_not_reported_as_an_orphan(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html") | {"out/_nav.html": "<nav>"})
    assert site.scan(root, want_orphans=True) == []


def test_no_entry_page_is_one_problem(tmp_path):
    files = {"out/a.html": "<p>", "out/404.html": "<p>"}
    root = build(tmp_path, files,
                 pyproject='[tool.site]\nentries = ["index.html"]\n')
    assert site.scan(root, want_orphans=True) == [
        "site: entry 'index.html' is missing"
    ]


def test_orphans_are_off_unless_asked(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html") | {"out/z.html": "<p>"})
    assert site.scan(root) == []


def test_broken_refs_and_orphans_report_together(tmp_path):
    files = entries("index.html", "404.html") | {
        "out/index.html": '<a href="gone.html">', "out/z.html": "<p>"}
    root = build(tmp_path, files)
    assert site.scan(root, want_orphans=True) == [
        "out/index.html:1: gone.html",
        "orphan: out/z.html",
    ]


def test_both_counts_appear_in_the_summary(tmp_path, monkeypatch, capsys):
    files = entries("index.html", "404.html") | {
        "out/index.html": '<a href="x">', "out/z.html": "<p>"}
    monkeypatch.setattr(site, "ROOT", build(tmp_path, files))
    assert site.main(["--orphans"]) == 1
    err = capsys.readouterr().err
    assert "1 broken reference(s), 1 orphan page(s)" in err


# --- vacuous pass and configured entries ------------------------------------


def test_an_empty_publish_tree_fails(tmp_path):
    root = build(tmp_path, {})
    (root / "out").mkdir()
    problems = site.scan(root)
    assert "site: out holds no pages" in problems
    assert "site: entry 'index.html' is missing" in problems
    assert "site: entry '404.html' is missing" in problems


def test_a_missing_entry_is_named(tmp_path):
    root = build(tmp_path, entries("index.html"))
    assert "site: entry '404.html' is missing" in site.scan(root)


def test_configured_entries_replace_the_defaults(tmp_path):
    root = build(
        tmp_path,
        {"out/home.html": '<a href="a.html">', "out/a.html": "<p>"},
        pyproject='[tool.site]\nentries = ["home.html"]\n',
    )
    assert site.scan(root, want_orphans=True) == []


def test_an_empty_entry_list_is_rejected(tmp_path):
    root = build(tmp_path, {"out/a.html": "<p>"},
                 pyproject='[tool.site]\nentries = []\n')
    assert site.scan(root) == [
        "site: [tool.site] entries must be a non-empty list of names"]


def test_an_unparseable_pyproject_is_named(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), pyproject="[tool.site\n")
    assert "pyproject.toml does not parse" in site.scan(root)[0]


def test_the_partial_prefix_is_configurable(tmp_path):
    root = build(
        tmp_path,
        entries("index.html", "404.html") | {"out/nav.html": "<nav>"},
        pyproject='[tool.site]\npartial-prefix = "nav"\n',
    )
    assert site.scan(root, want_orphans=True) == []


# --- deploy doc declaration --------------------------------------------------


def test_a_missing_deploy_doc_is_reported(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"))
    (root / site.DOC).unlink()
    assert site.scan(root) == [
        "site: DEPLOY-NETLIFY.md is missing — the deploy is undocumented"]


def test_a_doc_without_a_declaration_is_reported(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc="deployed to Netlify")
    assert site.scan(root) == [
        "site: DEPLOY-NETLIFY.md has no publish declaration — "
        "add a fenced 'publish = out' block"]


def test_a_superset_name_does_not_satisfy_the_check(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc=fenced("publish = outbox"))
    assert site.scan(root) == [
        "site: DEPLOY-NETLIFY.md declares publish = 'outbox', netlify.toml sets 'out'"]


def test_a_matching_declaration_passes(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc=fenced("publish = out"))
    assert site.scan(root) == []


def test_a_quoted_declaration_passes(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc=fenced('publish = "out"'))
    assert site.scan(root) == []


def test_a_trailing_slash_is_normalised_away(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc=fenced("publish = out/"))
    assert site.scan(root) == []


def test_a_leading_dot_slash_is_normalised_away(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc=fenced("publish = ./out"))
    assert site.scan(root) == []


def test_a_declaration_inside_a_fence_passes(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc="```toml\n[build]\npublish = out\n```")
    assert site.scan(root) == []


def test_a_mention_in_prose_does_not_count(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc="We used to set publish = dist.")
    assert "has no publish declaration" in site.scan(root)[0]


def test_a_repeated_identical_declaration_passes(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc=fenced("publish = out", "", "publish = out"))
    assert site.scan(root) == []


def test_two_different_declarations_are_ambiguous(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc=fenced("publish = out", "publish = dist"))
    assert site.scan(root) == [
        "site: DEPLOY-NETLIFY.md declares 2 different publish directories: dist, out"]


def test_an_ambiguity_is_reported_even_when_one_value_matches(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc=fenced("publish = dist", "publish = out"))
    assert "declares 2 different publish directories" in site.scan(root)[0]


def test_the_mismatch_names_the_declared_and_actual_paths(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc=fenced("publish = dist"))
    message = site.scan(root)[0]
    assert "'dist'" in message and "'out'" in message


# --- comments ----------------------------------------------------------------


def test_a_commented_declaration_is_ignored(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc="# publish = dist")
    assert "has no publish declaration" in site.scan(root)[0]


def test_a_commented_old_tree_does_not_create_an_ambiguity(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc=fenced("# publish = dist", "publish = out"))
    assert site.scan(root) == []


def test_a_commented_old_tree_with_a_matching_value_still_checks_the_live_one(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc=fenced("# publish = out", "publish = dist"))
    assert site.scan(root) == [
        "site: DEPLOY-NETLIFY.md declares publish = 'dist', netlify.toml sets 'out'"]


def test_a_trailing_comment_is_stripped(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc=fenced("publish = out  # do not change"))
    assert site.scan(root) == []


def test_a_trailing_comment_without_spacing_is_stripped(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc=fenced("publish = out#see notes"))
    assert site.scan(root) == []


def test_an_indented_commented_declaration_is_ignored(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc="    # publish = dist")
    assert "has no publish declaration" in site.scan(root)[0]


def test_two_live_declarations_are_still_ambiguous(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc=fenced("publish = out", "# publish = x", "publish = dist"))
    assert "declares 2 different publish directories" in site.scan(root)[0]


# --- fences ------------------------------------------------------------------


def test_a_declaration_outside_a_fence_is_ignored(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc="publish = dist")
    assert "has no publish declaration" in site.scan(root)[0]


def test_a_prose_example_cannot_compete_with_the_fenced_one(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc="Set publish = dist for the old tree.\n\n" + fenced("publish = out"))
    assert site.scan(root) == []


def test_a_declaration_before_the_first_fence_is_ignored(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc="publish = dist\n" + fenced("publish = out"))
    assert site.scan(root) == []


def test_a_tilde_fence_counts(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc=fenced("publish = out", info="").replace("```", "~~~"))
    assert site.scan(root) == []


def test_an_unterminated_fence_counts_to_the_end(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"), doc="```toml\npublish = out")
    assert site.scan(root) == []


def test_an_indented_fence_counts(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc="- config:\n\n      ```toml\n      publish = out\n      ```")
    assert site.scan(root) == []


def test_two_fenced_blocks_disagreeing_are_ambiguous(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc=fenced("publish = out") + "\n\n" + fenced("publish = dist"))
    assert "declares 2 different publish directories" in site.scan(root)[0]


def test_a_deeper_fence_does_not_close_the_outer_one(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc="```toml\npublish = out\n      ```\n      publish = dist\n```")
    assert "declares 2 different publish directories" in site.scan(root)[0]


def test_a_different_marker_inside_does_not_close(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc="```toml\npublish = out\n~~~\npublish = dist\n```")
    assert "declares 2 different publish directories" in site.scan(root)[0]


def test_a_shallower_fence_closes_the_block(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc="      ```toml\n      publish = out\n```\n\npublish = dist")
    assert site.scan(root) == []


def test_a_nested_example_does_not_invert_the_state(tmp_path):
    root = build(
        tmp_path, entries("index.html", "404.html"),
        doc="```toml\npublish = out\n      ```toml\n      publish = dist\n"
            "      ```\n```\n\npublish = never")
    assert "declares 2 different publish directories" in site.scan(root)[0]


def test_a_fence_at_the_same_indent_closes(tmp_path):
    root = build(tmp_path, entries("index.html", "404.html"),
                 doc="```toml\npublish = out\n```\n\npublish = dist")
    assert site.scan(root) == []


# --- fence stack --------------------------------------------------------------


def test_a_shallow_close_pops_the_nested_block_not_the_outer_one(tmp_path):
    root = build(
        tmp_path, entries("index.html", "404.html"),
        doc="      ```toml\n      publish = out\n            ~~~\n      ```\n      publish = dist")
    assert "declares 2 different publish directories" in site.scan(root)[0]


def test_a_deeper_fence_of_another_marker_opens_a_nested_block(tmp_path):
    root = build(
        tmp_path, entries("index.html", "404.html"),
        doc="```toml\npublish = out\n      ~~~\n      publish = dist\n      ~~~\n```")
    assert "declares 2 different publish directories" in site.scan(root)[0]


def test_depth_returns_to_the_enclosing_block_after_a_nested_close(tmp_path):
    root = build(
        tmp_path, entries("index.html", "404.html"),
        doc="      ```toml\n      publish = out\n            ~~~\n"
            "            publish = dist\n            ~~~\n"
            "      publish = out\n      ```\n\npublish = never")
    assert "declares 2 different publish directories" in site.scan(root)[0]


def test_a_deeper_fence_at_the_same_depth_as_the_top_does_not_open(tmp_path):
    root = build(
        tmp_path, entries("index.html", "404.html"),
        doc="```toml\npublish = out\n~~~\npublish = dist\n```")
    assert "declares 2 different publish directories" in site.scan(root)[0]


def test_an_unbalanced_nested_block_keeps_the_outer_open(tmp_path):
    root = build(
        tmp_path, entries("index.html", "404.html"),
        doc="```toml\npublish = out\n      ~~~\n```\n\npublish = dist")
    assert "declares 2 different publish directories" in site.scan(root)[0]
