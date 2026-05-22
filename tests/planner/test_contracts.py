def test_planner_contracts_import_without_streamlit() -> None:
    import planner  # noqa: F401
    from planner.contracts import ProcessingResult, ReviewValidationRequest

    result = ProcessingResult(session_id="s", workspace_path="/w", upload_path="/u")
    assert result.status == "idle"
    request = ReviewValidationRequest(
        review_bundle_path="/bundle.json",
        struct_patch=[],
        main_entry=None,
        electric_board=None,
        require_markers=True,
    )
    assert request.require_markers is True
