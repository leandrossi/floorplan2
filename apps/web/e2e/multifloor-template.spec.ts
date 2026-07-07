import { expect, test, type Page } from "@playwright/test";

const batchProjectId = "project-multifloor-batch";
const incompleteProjectId = "project-multifloor-incomplete";

const catalogCandidate = {
  candidate_id: "candidate-1",
  sample_id: "high_quality/13137",
  label: "2 dormitorios, 1 bano",
  environment_counts: {
    dormitorios: 2,
    banos: 1,
    cocina: 1,
    living_comedor: 1,
    lavadero: 0,
    cochera: 0,
    oficina_escritorio: 0,
    otros: 0,
  },
  environment_counts_by_floor: [
    {
      dormitorios: 2,
      banos: 1,
      cocina: 1,
      living_comedor: 1,
      lavadero: 0,
      cochera: 0,
      oficina_escritorio: 0,
      otros: 0,
    },
    {
      dormitorios: 1,
      banos: 1,
      cocina: 1,
      living_comedor: 1,
      lavadero: 0,
      cochera: 0,
      oficina_escritorio: 0,
      otros: 0,
    },
  ],
  match_quality: "exact",
  match_explanation: "Exact match",
  rank: 1,
  sample_floor_count: 2,
  preview_url: "/api/cubicasa-floorplans/high_quality%2F13137/preview",
  preview_urls: [
    "/api/cubicasa-floorplans/high_quality%2F13137/preview",
    "/api/cubicasa-floorplans/high_quality%2F13137/preview?floor=2",
  ],
};

const reviewBundle = {
  version: 1,
  grid_shape: [3, 4],
  cell_size_m: 0.05,
  struct_encoding: {
    "0": "outdoor",
    "1": "wall",
    "2": "window",
    "3": "door",
    "4": "interior",
  },
  struct: [
    [0, 0, 0, 0],
    [3, 4, 4, 1],
    [0, 4, 4, 4],
  ],
  rooms: [
    [0, 0, 0, 0],
    [0, 1, 1, 0],
    [0, 2, 2, 2],
  ],
  rooms_inferred: [
    [0, 0, 0, 0],
    [0, 0, 0, 0],
    [0, 0, 0, 0],
  ],
};

function floorRow(index: number, status: string, sourceType: "upload" | "generated" | "drawn" = "generated") {
  const floorId = `floor-${index}`;
  const configured = status !== "pending_source";
  return {
    floor_id: floorId,
    floor_index: index,
    label: index === 0 ? "Planta baja" : `Planta ${index}`,
    source_type: sourceType,
    status,
    is_main_floor: index === 0,
    template_id: null,
    active_upload: configured
      ? {
          floorplan_upload_id: `upload-${floorId}`,
          original_filename: `${floorId}.png`,
          file_size_bytes: 128,
          validation_status: "valid",
          mime_type: "image/png",
          source_url:
            sourceType === "upload"
              ? `/api/storage/uploads/${floorId}.png`
              : `/api/cubicasa-floorplans/high_quality%2F13137/preview?floor=${index + 1}`,
          preview_url:
            sourceType === "upload"
              ? `/api/storage/uploads/${floorId}-preview.png`
              : `/api/cubicasa-floorplans/high_quality%2F13137/preview?floor=${index + 1}`,
        }
      : null,
    latest_planner_run:
      status === "ready_for_review" || status === "approved"
        ? {
            planner_run_id: `run-floor-${index}`,
            status: "succeeded",
            phase: "review",
            progress: 1,
            pipeline_version: "generated",
            error_code: null,
            error_message: null,
          }
        : null,
    review_id: status === "ready_for_review" || status === "approved" ? `review-floor-${index}` : null,
  };
}

function projectState(
  projectId: string,
  floors: ReturnType<typeof floorRow>[],
  overrides: Record<string, unknown> = {},
) {
  const allReady = floors.length > 0 && floors.every((floor) => floor.status === "ready_for_review");
  const allApproved = floors.length > 0 && floors.every((floor) => floor.status === "approved");
  const latestUpload = [...floors].reverse().find((floor) => floor.active_upload)?.active_upload ?? null;
  return {
    project_id: projectId,
    status: allApproved ? "approved" : allReady ? "review" : "qualified",
    current_step: allApproved ? "risk" : allReady ? "plan-validation" : "upload",
    entry_context: "self_serve",
    selected_proposal_id: null,
    selected_security_level: null,
    qualification: {
      property_type: "house",
      occupancy_type: "owner",
      objective: "prevent_intrusion",
      city_area: "Lisbon",
    },
    floor_count: floors.length,
    global_source_type: floors[0]?.source_type ?? null,
    main_floor_index: 0,
    floors,
    active_floor_id: floors.find((floor) => floor.status !== "approved")?.floor_id ?? floors[0]?.floor_id ?? null,
    active_upload: latestUpload,
    latest_planner_run: null,
    available_artifacts: [],
    ...overrides,
  };
}

async function installMultifloorApi(page: Page, projectId: string) {
  let floors: ReturnType<typeof floorRow>[] = [];
  let project = projectState(projectId, floors);
  const trackedRequests: string[] = [];

  await page.addInitScript((id) => {
    for (const step of ["qualification", "upload", "plan-validation", "room-naming", "main-entry", "alarm-panel-location", "risk", "proposal"]) {
      window.localStorage.setItem(`floorplan2.visualGuidance.dismissed:${id}:${step}`, "true");
    }
  }, projectId);

  page.on("request", (request) => {
    const url = request.url();
    if (url.includes(projectId)) {
      trackedRequests.push(`${request.method()} ${url}`);
    }
  });

  const matchesProjectApi = (url: URL) => url.pathname.includes(`/projects/${projectId}`);

  await page.route("**/projects", async (route) => {
    if (route.request().method() !== "POST") {
      await route.fallback();
      return;
    }
    floors = [];
    project = projectState(projectId, floors, {
      status: "draft",
      current_step: "qualification",
      qualification: null,
      floor_count: 0,
      global_source_type: null,
      active_floor_id: null,
      active_upload: null,
    });
    await route.fulfill({ json: project });
  });

  await page.route(`**/projects/${projectId}/qualification`, async (route) => {
    expect(route.request().method()).toBe("PATCH");
    const body = route.request().postDataJSON() as Record<string, unknown>;
    project = projectState(projectId, floors, {
      status: "qualified",
      current_step: "upload",
      qualification: {
        property_type: body.property_type ?? "house",
        occupancy_type: body.occupancy_type ?? "owner",
        objective: body.objective ?? "prevent_intrusion",
        city_area: body.city_area ?? "Lisbon",
      },
    });
    await route.fulfill({ json: project });
  });

  await page.route(`**/projects/${projectId}`, async (route) => {
    if (route.request().method() !== "GET") {
      await route.fallback();
      return;
    }
    await route.fulfill({ json: project });
  });

  await page.route(`**/projects/${projectId}/floors`, async (route) => {
    expect(route.request().method()).toBe("PUT");
    const body = route.request().postDataJSON() as { floor_count: number };
    floors = Array.from({ length: body.floor_count }, (_, index) => floorRow(index, "pending_source"));
    project = projectState(projectId, floors);
    await route.fulfill({
      json: {
        floor_count: floors.length,
        global_source_type: null,
        main_floor_index: 0,
        floors,
      },
    });
  });

  await page.route(`**/projects/${projectId}/floors/source`, async (route) => {
    expect(route.request().method()).toBe("PATCH");
    const body = route.request().postDataJSON() as { source_type: "upload" | "generated" | "drawn" };
    floors = floors.map((floor) => ({ ...floor, source_type: body.source_type }));
    project = projectState(projectId, floors);
    await route.fulfill({
      json: {
        floor_count: floors.length,
        global_source_type: body.source_type,
        main_floor_index: 0,
        floors,
      },
    });
  });

  await page.route(`**/projects/${projectId}/floors/*/generated-floorplans`, async (route) => {
    if (route.request().method() !== "POST") {
      await route.fallback();
      return;
    }
    const body = route.request().postDataJSON() as { floor_profiles: unknown[] };
    expect(body.floor_profiles).toHaveLength(floors.length);
    await route.fulfill({
      json: {
        search_id: "search-1",
        limit: 10,
        total_candidates_found: 1,
        variants_returned: 1,
        coverage_status: "partial",
        candidates: [
          {
            ...catalogCandidate,
            sample_floor_count: floors.length,
            environment_counts_by_floor: Array.from({ length: floors.length }, () => catalogCandidate.environment_counts),
            preview_urls: Array.from(
              { length: floors.length },
              (_, index) => `/api/cubicasa-floorplans/high_quality%2F13137/preview?floor=${index + 1}`,
            ),
          },
        ],
      },
    });
  });

  await page.route(`**/projects/${projectId}/floors/*/generated-floorplans/*/select`, async (route) => {
    if (route.request().method() !== "POST") {
      await route.fallback();
      return;
    }
    floors = floors.map((floor) =>
      floors.length === 1 ? floorRow(floor.floor_index, "ready_for_review", "generated") : { ...floor, status: "source_configured" },
    );
    project = projectState(projectId, floors);
    await route.fulfill({
      json: {
        floorplan_upload_id: "upload-1",
        validation_status: "valid",
        original_filename: "catalog-floorplan-1.png",
        file_size_bytes: 128,
        mime_type: "image/png",
        source_url: "/api/storage/uploads/catalog-floorplan-1.png",
        preview_url: null,
      },
    });
  });

  await page.route(`**/projects/${projectId}/floors/*/floorplan-uploads`, async (route) => {
    if (route.request().method() !== "POST") {
      await route.fallback();
      return;
    }
    const requestUrl = new URL(route.request().url());
    const floorId = requestUrl.pathname.split("/floors/")[1]?.split("/")[0] ?? "";
    floors = floors.map((floor) =>
      floor.floor_id === floorId
        ? floorRow(floor.floor_index, floors.length === 1 ? "ready_for_review" : "source_configured", "upload")
        : floor,
    );
    project = projectState(projectId, floors);
    await route.fulfill({
      json: {
        floorplan_upload_id: `upload-${floorId}`,
        validation_status: "valid",
        original_filename: `${floorId}.png`,
        file_size_bytes: 128,
        mime_type: "image/png",
        source_url: `/api/storage/uploads/${floorId}.png`,
        preview_url: `/api/storage/uploads/${floorId}-preview.png`,
      },
    });
  });

  await page.route(`**/projects/${projectId}/floors/process-batch`, async (route) => {
    expect(route.request().method()).toBe("POST");
    floors = floors.map((floor) => floorRow(floor.floor_index, "ready_for_review", floor.source_type));
    project = projectState(projectId, floors);
    await route.fulfill({ json: project });
  });

  const roomCandidates = [
    { room_key: "room_1", source: "detected", raw_id: 1, required: true, name: null },
    { room_key: "room_2", source: "detected", raw_id: 2, required: true, name: null },
  ];
  const reviewState = new Map<string, {
    room_names_json: Array<Record<string, unknown>>;
    main_entry_json: number[] | null;
    alarm_panel_location_json: number[] | null;
    approved_at: string | null;
  }>();
  function stateFor(floorId: string) {
    if (!reviewState.has(floorId)) {
      reviewState.set(floorId, {
        room_names_json: roomCandidates.map((candidate) => ({ ...candidate, name: "" })),
        main_entry_json: null,
        alarm_panel_location_json: null,
        approved_at: null,
      });
    }
    return reviewState.get(floorId)!;
  }
  function reviewPayload(floorId: string, stage = "plan-validation", forApproval = false) {
    const state = stateFor(floorId);
    const floor = floors.find((entry) => entry.floor_id === floorId);
    const mainFloor = floors.find((entry) => entry.is_main_floor) ?? floors[0];
    const mainState = mainFloor ? stateFor(mainFloor.floor_id) : state;
    const panelCount = floors.filter((entry) => stateFor(entry.floor_id).alarm_panel_location_json).length;
    const names = new Map(state.room_names_json.map((item) => [String(item.room_key), String(item.name ?? "")]));
    const missingRooms = roomCandidates.filter((candidate) => !names.get(candidate.room_key)?.trim());
    const blocking_errors = [
      ...missingRooms.map((candidate) => `Room name is required for ${candidate.room_key}.`),
      ...((forApproval || (stage === "main-entry" && floor?.is_main_floor)) && !mainState.main_entry_json
        ? ["Main door marker is required on Planta baja."]
        : []),
      ...((forApproval || stage === "alarm-panel-location") && panelCount !== 1
        ? [panelCount === 0 ? "Alarm panel marker is required on one floor." : "Alarm panel marker can only be placed on one floor."]
        : []),
    ];
    return {
      review_id: `review-${floorId}`,
      project_id: projectId,
      floor_id: floorId,
      planner_run_id: `run-${floorId}`,
      status: state.approved_at ? "approved" : "draft",
      main_entry_json: state.main_entry_json,
      alarm_panel_location_json: state.alarm_panel_location_json,
      electric_board_json: state.alarm_panel_location_json,
      alarm_panel_criteria_json: null,
      room_candidates: roomCandidates.map((candidate) => ({ ...candidate, name: names.get(candidate.room_key) ?? null })),
      room_names_json: state.room_names_json,
      struct_patch_json: [],
      validation: {
        blocking_errors,
        warnings: [],
        checklist: [
          { id: "room_names_required", label: "Required room names", ok: missingRooms.length === 0, blocks_proposal: true },
          { id: "marker_main", label: "Main door", ok: Boolean(mainState.main_entry_json), blocks_proposal: true },
          { id: "marker_board", label: "Alarm panel", ok: panelCount === 1, blocks_proposal: true },
        ],
        approval_allowed: blocking_errors.length === 0,
        field_errors: Object.fromEntries(missingRooms.map((candidate) => [`room_names_json.${candidate.room_key}.name`, ["Room name is required."]])),
      },
      artifacts: {
        review_bundle_artifact_id: `bundle-${floorId}`,
        review_bundle_url: `/api/artifacts/bundle-${floorId}/content?token=bundle-token`,
        review_preview_url: `/api/artifacts/preview-${floorId}/content?token=preview-token`,
        approved_artifact_id: state.approved_at ? `approved-${floorId}` : null,
        corrected_preview_url: null,
      },
      approved_at: state.approved_at,
    };
  }

  await page.route(`**/projects/${projectId}/floors/*/review**`, async (route) => {
    const requestUrl = new URL(route.request().url());
    const floorId = requestUrl.pathname.split("/floors/")[1]?.split("/")[0] ?? "floor-0";
    const state = stateFor(floorId);
    const floor = floors.find((entry) => entry.floor_id === floorId);
    const stage = requestUrl.searchParams.get("stage") ?? String(project.current_step ?? "plan-validation");
    if (requestUrl.pathname.endsWith("/approve")) {
      const payload = reviewPayload(floorId, "alarm-panel-location", true);
      if (!payload.validation.approval_allowed) {
        await route.fulfill({ status: 409, json: payload.validation });
        return;
      }
      state.approved_at = "2026-07-03T00:00:00Z";
      floors = floors.map((floor) => floor.floor_id === floorId ? floorRow(floor.floor_index, "approved", floor.source_type) : floor);
      project = projectState(projectId, floors, { current_step: floors.every((floor) => floor.status === "approved") ? "risk" : "alarm-panel-location" });
      await route.fulfill({ json: reviewPayload(floorId) });
      return;
    }
    if (route.request().method() === "PATCH") {
      const body = route.request().postDataJSON() as {
        room_names_json?: Array<Record<string, unknown>>;
        main_entry_json?: number[] | null;
        electric_board_json?: number[] | null;
        alarm_panel_location_json?: number[] | null;
      };
      if ("room_names_json" in body) state.room_names_json = body.room_names_json ?? [];
      if ("main_entry_json" in body) state.main_entry_json = floor?.is_main_floor ? body.main_entry_json ?? null : null;
      if ("electric_board_json" in body || "alarm_panel_location_json" in body) {
        const marker = body.electric_board_json ?? body.alarm_panel_location_json ?? null;
        if (marker) {
          for (const entry of floors) stateFor(entry.floor_id).alarm_panel_location_json = null;
        }
        state.alarm_panel_location_json = marker;
      }
    } else if (route.request().method() === "GET") {
      if (stage === "main-entry" && floor?.is_main_floor && !state.main_entry_json) state.main_entry_json = [1, 0];
      if (stage === "alarm-panel-location" && !floors.some((entry) => stateFor(entry.floor_id).alarm_panel_location_json)) {
        state.alarm_panel_location_json = [1, 1];
      }
    }
    await route.fulfill({ json: reviewPayload(floorId, stage) });
  });

  await page.route(`**/projects/${projectId}/floors/*/risk`, async (route) => {
    const requestUrl = new URL(route.request().url());
    const floorId = requestUrl.pathname.split("/floors/")[1]?.split("/")[0] ?? "floor-0";
    const floor = floors.find((entry) => entry.floor_id === floorId) ?? floors[0];
    await route.fulfill({
      json: {
        floor_id: floorId,
        floor_index: floor?.floor_index ?? 0,
        review_id: `review-${floorId}`,
        artifact_id: `risk-${floorId}`,
        summary_text: `${floor?.label ?? floorId} diagnosis ready.`,
        risk_overlay_url: null,
        legend: [],
        details: ["Ready."],
      },
    });
  });
  await page.route(`**/projects/${projectId}/risk**`, async (route) => {
    await route.fulfill({
      json: {
        status: "ready",
        review_id: "review-floor-0",
        artifact_id: "risk-artifact",
        summary_text: "All floors are covered.",
        risk_overlay_url: null,
        legend: [],
        details: ["Coverage is ready."],
        floor_risks: floors.map((floor) => ({
          floor_id: floor.floor_id,
          floor_index: floor.floor_index,
          review_id: `review-${floor.floor_id}`,
          artifact_id: `risk-${floor.floor_id}`,
          summary_text: `${floor.label} diagnosis ready.`,
          risk_overlay_url: null,
          legend: [],
          details: ["Ready."],
        })),
      },
    });
  });

  await page.route(`**/projects/${projectId}/proposals**`, async (route) => {
    await route.fulfill({
      json: {
        project_id: projectId,
        proposals: [
          {
            proposal_id: "proposal-basic",
            security_level: "standard",
            label: "Recommended kit",
            status: "ready",
            summary_text: "Covers every floor.",
            positioning_text: null,
            simple_explanation: null,
            device_counts: { sensor: floors.length },
            devices: floors.map((floor) => ({ id: `device-${floor.floor_id}`, device_type: "sensor", label: `${floor.label} sensor`, cell: [1, 1], floor_id: floor.floor_id, floor_index: floor.floor_index })),
            total_devices: floors.length,
            grid_h: 3,
            grid_w: 4,
            overlay_url: null,
            is_recommended: true,
            is_selected: false,
          },
        ],
      },
    });
  });

  await page.route("**/api/artifacts/bundle-*/content**", async (route) => {
    const requestUrl = new URL(route.request().url());
    const match = requestUrl.pathname.match(/bundle-(floor-\d+)/);
    const floorId = match?.[1] ?? "floor-0";
    const floorIndex = Number(floorId.split("-")[1] ?? "0");
    await route.fulfill({
      json:
        floorIndex === 0
          ? reviewBundle
          : {
              ...reviewBundle,
              struct: [
                [0, 0, 0, 0],
                [0, 4, 4, 1],
                [0, 4, 4, 4],
              ],
            },
    });
  });

  const transparentPng = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII=",
    "base64",
  );

  await page.route("**/api/storage/**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "image/png",
      body: transparentPng,
    });
  });

  await page.route("**/api/artifacts/preview-*/content**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "image/png",
      body: transparentPng,
    });
  });
  await page.route("**/api/cubicasa-floorplans/**/preview**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "image/png",
      body: Buffer.from(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII=",
        "base64",
      ),
    });
  });

  await page.route("**/events", async (route) => {
    await route.fulfill({ status: 204, body: "" });
  });

  return {
    trackedRequests,
    getProject: () => project,
  };
}

async function dismissVisualGuidance(page: Page) {
  const closeButton = page.getByRole("button", { name: "Close example" });
  if (await closeButton.isVisible().catch(() => false)) {
    await closeButton.click();
  }
}

test("2-floor catalog batch reaches validation with floor switcher", async ({ page }) => {
  const api = await installMultifloorApi(page, batchProjectId);

  await page.goto(`/cliente-final/plan/${batchProjectId}`);
  await dismissVisualGuidance(page);
  await expect(page.getByRole("heading", { level: 1, name: "Upload the floorplan" })).toBeVisible();
  await page.getByRole("button", { name: "2" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("tab", { name: "Floor plan catalog" }).click();

  await page.getByRole("button", { name: "Search" }).click();
  await page.getByRole("button", { name: "Use this plan" }).click();
  await expect(page.getByText("2 of 2 floors configured")).toBeVisible();
  await page.getByRole("button", { name: "Analyze floorplans" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeVisible();
  await expect(page.getByRole("tab", { name: /Planta baja/i })).toBeVisible();
  await expect(page.getByRole("tab", { name: /Planta 1/i })).toBeVisible();

  await page.getByRole("tab", { name: /Planta 1/i }).click();
  await expect(page.getByRole("tab", { name: /Planta 1/i })).toHaveAttribute("aria-selected", "true");

  expect(api.trackedRequests.some((request) => request.includes("/floors") && request.startsWith("PUT"))).toBe(true);
  expect(api.trackedRequests.some((request) => request.includes("/floors/source") && request.startsWith("PATCH"))).toBe(
    true,
  );
  expect(
    api.trackedRequests.some((request) => request.includes("/floors/process-batch") && request.startsWith("POST")),
  ).toBe(true);
});

test("2-floor upload batch shows detected plan and original upload for each floor", async ({ page }) => {
  const projectId = "project-multifloor-upload-2";
  const api = await installMultifloorApi(page, projectId);

  await page.goto(`/cliente-final/plan/${projectId}`);
  await dismissVisualGuidance(page);
  await expect(page.getByRole("heading", { level: 1, name: "Upload the floorplan" })).toBeVisible();
  await page.getByRole("button", { name: "2" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("tab", { name: "Upload file or photo" }).click();

  await page.getByLabel("File for Planta baja").setInputFiles({
    name: "ground-floor.png",
    mimeType: "image/png",
    buffer: Buffer.from("ground-floor"),
  });
  await page.getByRole("button", { name: "Save Planta baja file" }).click();
  await expect(page.getByText("1 of 2 floors configured")).toBeVisible();
  await expect(page.getByLabel("File for Planta 1")).toBeVisible();

  const floorOneUploadCount = api.trackedRequests.filter(
    (request) => request.startsWith("POST") && request.includes("/floors/floor-1/floorplan-uploads"),
  ).length;
  await page.getByRole("button", { name: "Save Planta 1 file" }).click();
  await expect(page.getByText("Choose a file for Planta 1.")).toBeVisible();
  expect(
    api.trackedRequests.filter(
      (request) => request.startsWith("POST") && request.includes("/floors/floor-1/floorplan-uploads"),
    ),
  ).toHaveLength(floorOneUploadCount);

  await page.getByLabel("File for Planta 1").setInputFiles({
    name: "first-floor.png",
    mimeType: "image/png",
    buffer: Buffer.from("first-floor"),
  });
  await page.getByRole("button", { name: "Save Planta 1 file" }).click();
  await expect(page.getByText("2 of 2 floors configured")).toBeVisible();
  await page.getByRole("button", { name: "Analyze floorplans" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeVisible();
  const originalPreview = page.getByRole("img", { name: "Uploaded floorplan reference" });

  await page.getByRole("tab", { name: /Planta baja/i }).click();
  await expect(page.getByLabel("Detected floorplan")).toBeVisible();
  await expect(page.getByRole("img", { name: "Roboflow result preview" })).toHaveCount(0);
  await expect(page.getByText("Roboflow result")).toHaveCount(0);
  await expect(originalPreview).toHaveAttribute("src", /\/api\/storage\/uploads\/floor-0-preview\.png/);

  await page.getByRole("tab", { name: /Planta 1/i }).click();
  await expect(page.getByLabel("Detected floorplan")).toBeVisible();
  await expect(page.getByRole("img", { name: "Roboflow result preview" })).toHaveCount(0);
  await expect(originalPreview).toHaveAttribute("src", /\/api\/storage\/uploads\/floor-1-preview\.png/);
});
test("incomplete multifloor setup blocks batch continue", async ({ page }) => {
  await installMultifloorApi(page, incompleteProjectId);

  await page.goto(`/cliente-final/plan/${incompleteProjectId}`);
  await dismissVisualGuidance(page);
  await expect(page.getByRole("heading", { level: 1, name: "Upload the floorplan" })).toBeVisible();
  await page.getByRole("button", { name: "2" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("tab", { name: "Upload file or photo" }).click();

  await page.getByLabel("File for Planta baja").setInputFiles({
    name: "plan.png",
    mimeType: "image/png",
    buffer: Buffer.from("fake"),
  });
  await page.getByRole("button", { name: "Save Planta baja file" }).click();

  await expect(page.getByLabel("File for Planta 1")).toBeVisible();
  await page.getByRole("button", { name: "Save Planta 1 file" }).click();
  await expect(page.getByText("Choose a file for Planta 1.")).toBeVisible();
  await expect(page.getByText("1 of 2 floors configured")).toBeVisible();
  await expect(page.getByRole("button", { name: "Analyze floorplans" })).toHaveCount(0);
});


test("2-floor room naming routes to incomplete floor before main door", async ({ page }) => {
  const projectId = "project-room-names-incomplete-2";
  await installMultifloorApi(page, projectId);
  await configureCatalogFloors(page, projectId, 2);

  await page.getByRole("button", { name: "Confirm plan and continue" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Name the rooms" })).toBeVisible();
  await page.getByLabel("Area 1 room name").fill("Living");
  await page.getByLabel("Area 2 room name").fill("Kitchen");
  await page.waitForTimeout(700);

  const nextFloorButton = page.getByRole("button", { name: "Save and go to Planta 1" });
  await expect(nextFloorButton).toBeEnabled();
  await nextFloorButton.click();
  await expect(page.getByRole("tab", { name: /Planta 1/i })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("heading", { level: 1, name: "Mark the main door" })).toHaveCount(0);
});

test("2-floor duplicate room names block main-door transition", async ({ page }) => {
  const projectId = "project-room-names-duplicate-2";
  await installMultifloorApi(page, projectId);
  await configureCatalogFloors(page, projectId, 2);

  await page.getByRole("button", { name: "Confirm plan and continue" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Name the rooms" })).toBeVisible();
  await page.getByLabel("Area 1 room name").fill("Living");
  await page.getByLabel("Area 2 room name").fill("Kitchen");
  await page.waitForTimeout(700);
  await page.getByRole("tab", { name: /Planta 1/i }).click();
  await page.getByLabel("Area 1 room name").fill("Living");
  await page.getByLabel("Area 2 room name").fill("Bedroom");
  await page.waitForTimeout(700);

  await expect(page.getByText('Duplicate room name "Living" is used by Planta baja Area 1, Planta 1 Area 1.')).toBeVisible();
  await expect(page.getByText("Room name must be unique across floors.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Continue to main door" })).toBeDisabled();
});

async function startBeginnerPlan(page: Page, projectId: string) {
  await page.goto("/cliente-final/");
  await page.getByRole("button", { name: "Start my plan" }).click();
  await expect(page).toHaveURL(new RegExp(`/cliente-final/plan/${projectId}`));
  await dismissVisualGuidance(page);
  await expect(page.getByRole("heading", { level: 1, name: "Tell us about the home" })).toBeVisible();
  await dismissVisualGuidance(page);
  await page.getByLabel("City or area").fill("Buenos Aires");
  await page.getByRole("button", { name: "Continue to upload" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Upload the floorplan" })).toBeVisible();
}

async function configureCatalogFloors(page: Page, projectId: string, floorCount: number, fromLanding = false) {
  if (fromLanding) {
    await startBeginnerPlan(page, projectId);
  } else {
    await page.goto(`/cliente-final/plan/${projectId}`);
    await dismissVisualGuidance(page);
    await expect(page.getByRole("heading", { level: 1, name: "Upload the floorplan" })).toBeVisible();
  }
  await page.getByRole("button", { name: String(floorCount) }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("tab", { name: "Floor plan catalog" }).click();
  await page.getByRole("button", { name: "Search" }).click();
  await page.getByRole("button", { name: "Use this plan" }).click();
  if (floorCount === 1) {
    await expect(page.getByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeVisible();
  } else {
    await expect(page.getByText(`${floorCount} of ${floorCount} floors configured`)).toBeVisible();
    await page.getByRole("button", { name: "Analyze floorplans" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeVisible();
  }
}

async function completeWorkflowReview(page: Page, floorCount: number) {
  await page.getByRole("button", { name: "Confirm plan and continue" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Name the rooms" })).toBeVisible();

  for (let floorIndex = 0; floorIndex < floorCount; floorIndex += 1) {
    if (floorCount > 1) {
      const tabName = floorIndex === 0 ? /Planta baja/i : new RegExp(`Planta ${floorIndex}`, "i");
      const tab = page.getByRole("tab", { name: tabName });
      await tab.click();
      await expect(tab).toHaveAttribute("aria-selected", "true");
    }
    await page.getByLabel("Area 1 room name").fill(floorIndex === 0 ? "Living" : `Room ${floorIndex}A`);
    await page.getByLabel("Area 2 room name").fill(floorIndex === 0 ? "Kitchen" : `Room ${floorIndex}B`);
    await page.waitForTimeout(700);
  }

  const continueButton = page.getByRole("button", { name: /Continue to main door|Confirm completed names/ });
  await expect(continueButton).toBeEnabled();
  await continueButton.click();
  await expect(page.getByRole("heading", { level: 1, name: "Mark the main door" })).toBeVisible();
  await page.getByRole("button", { name: "Confirm main door and continue" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Donde ponemos el panel de alarmas" })).toBeVisible();

  await page.getByRole("button", { name: /Confirm panel and view diagnosis|Generating/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Review the diagnosis" })).toBeVisible();
  await page.getByRole("button", { name: /View recommended kit|Continue to recommended kit|View protection plan/i }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Review the recommended kit" })).toBeVisible();
}

for (const floorCount of [1, 2, 3] as const) {
  test(`${floorCount}-floor beginner catalog workflow reaches recommended kit`, async ({ page }) => {
    const projectId = `project-beginner-complete-${floorCount}`;
    await installMultifloorApi(page, projectId);
    await configureCatalogFloors(page, projectId, floorCount, true);
    await completeWorkflowReview(page, floorCount);
  });
}