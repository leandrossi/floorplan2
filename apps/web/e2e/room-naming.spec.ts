import { expect, test, type Page } from "@playwright/test";

const projectId = "project-room-naming";
const uploadProjectId = "project-upload";
const recommendedKitProjectId = "project-recommended-kit";
const salesProjectId = "project-sales-checkout";
const selfServeCheckoutProjectId = "project-self-checkout";
type RoomNamePayload = {
  current_step?: string;
  room_names_json?: Array<{
    room_key: string;
    source: string;
    raw_id: number;
    name: string;
  }>;
};

const project = {
  project_id: projectId,
  status: "review",
  current_step: "room-naming",
  entry_context: "self_serve",
  selected_proposal_id: null,
  selected_security_level: null,
  qualification: null,
  active_upload: {
    floorplan_upload_id: "upload-1",
    validation_status: "valid",
    original_filename: "floorplan.png",
    file_size_bytes: 1234,
    preview_url: "/storage/uploads/floorplan.png",
  },
  latest_planner_run: {
    planner_run_id: "run-1",
    status: "succeeded",
    phase: "review",
    progress: 1,
    error_code: null,
    error_message: null,
  },
  available_artifacts: [
    {
      artifact_id: "upload-preview-1",
      kind: "upload_preview",
      url: "/storage/uploads/floorplan.png",
      mime_type: "image/png",
    },
  ],
};

const uploadedProject = {
  ...project,
  project_id: uploadProjectId,
  current_step: "plan-validation",
  latest_planner_run: {
    planner_run_id: "run-upload",
    status: "succeeded",
    phase: "review",
    progress: 1,
    error_code: null,
    error_message: null,
  },
  available_artifacts: [
    {
      artifact_id: "upload-preview-upload",
      kind: "upload_preview",
      url: "/storage/uploads/uploaded-floorplan.png",
      mime_type: "image/png",
    },
    {
      artifact_id: "review-bundle-upload",
      kind: "review_bundle",
      url: "/storage/review/upload-bundle.json",
      mime_type: "application/json",
    },
  ],
};

const uploadStartProject = {
  ...uploadedProject,
  status: "qualified",
  current_step: "upload",
  active_upload: null,
  latest_planner_run: null,
  available_artifacts: [],
};

const uploadProcessingProject = {
  ...uploadedProject,
  status: "processing",
  current_step: "processing",
  latest_planner_run: {
    planner_run_id: "run-upload",
    status: "processing",
    phase: "rasterizing",
    progress: 0.4,
    error_code: null,
    error_message: null,
  },
  available_artifacts: [
    {
      artifact_id: "upload-preview-upload",
      kind: "upload_preview",
      url: "/storage/uploads/uploaded-floorplan.png",
      mime_type: "image/png",
    },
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

const recommendedProposal = {
  proposal_id: "proposal-recommended",
  security_level: "recommended",
  label: "Recommended",
  status: "ready",
  summary_text: "Balanced protection",
  positioning_text: "Balanced",
  simple_explanation: "Balanced protection for the home.",
  device_counts: { panel: 1, keyboard: 1, magnetic: 2 },
  devices: [
    { id: "panel-1", device_type: "panel", label: "Panel Hall", cell: [1, 1] },
    { id: "keyboard-1", device_type: "keyboard", label: "Keyboard Hall", cell: [1, 2] },
    { id: "magnetic-1", device_type: "magnetic", label: "Magnetic Kitchen", cell: [2, 1] },
    { id: "magnetic-2", device_type: "magnetic", label: "Magnetic Outdoor", cell: [0, 0] },
  ],
  total_devices: 4,
  grid_h: 3,
  grid_w: 4,
  overlay_url: null,
  is_recommended: true,
  is_selected: true,
};

const kitPriceSnapshot = {
  kit_price_snapshot_id: "snapshot-recommended",
  project_id: selfServeCheckoutProjectId,
  proposal_id: recommendedProposal.proposal_id,
  status: "draft",
  selected_security_level: "recommended",
  package_label: "Recommended",
  line_items: [
    {
      sku: "PANEL-1",
      name: "Alarm panel",
      device_type: "panel",
      purpose: "control",
      quantity: 1,
      unit_price_cents: 12000,
      subtotal_cents: 12000,
    },
  ],
  subtotal_cents: 12000,
  tax_cents: 0,
  discount_cents: 0,
  total_cents: 12000,
  currency: "EUR",
  expires_at: "2026-06-09T00:00:00Z",
  checkout_available: true,
  blocking_reason: null,
};

test("Room Naming smoke covers API payload, validation, and matrix highlight", async ({ page }) => {
  const patchBodies: RoomNamePayload[] = [];
  const requests: string[] = [];
  const pageErrors: string[] = [];
  const consoleMessages: string[] = [];
  page.on("request", (request) => {
    const url = request.url();
    if (url.includes(projectId) || url.includes("/api/")) requests.push(`${request.method()} ${url}`);
  });
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("console", (message) => consoleMessages.push(`${message.type()}: ${message.text()}`));
  await installMockApi(page, patchBodies);

  await page.goto(`/cliente-final/plan/${projectId}`);

  try {
    await expect(page.getByRole("heading", { level: 1, name: "Name the rooms" })).toBeVisible();
  } catch (error) {
    console.log(
      JSON.stringify(
        {
          bodyText: await page.locator("body").innerText(),
          consoleMessages,
          pageErrors,
          requests,
        },
        null,
        2,
      ),
    );
    throw error;
  }
  await expect(page.getByText(/Detected room/i)).toHaveCount(0);
  await expect(page.getByText(/Inferred room/i)).toHaveCount(0);

  const firstRoom = page.getByLabel("Area 1 room name");
  const secondRoom = page.getByLabel("Area 2 room name");
  await expect(firstRoom).toHaveValue("");
  await expect(firstRoom).toHaveAttribute("placeholder", "e.g. Bedroom");

  const initialPixels = await readRoomPixels(page);
  await secondRoom.focus();
  await expect.poll(async () => {
    const nextPixels = await readRoomPixels(page);
    return pixelDistance(initialPixels.room2, nextPixels.room2);
  }).toBeGreaterThan(20);

  await firstRoom.fill("Hall");
  await secondRoom.fill(" hall ");
  await expect(page.getByText("Room name must be unique.")).toHaveCount(2);
  await expect(page.getByRole("button", { name: "Continue to main door" })).toBeDisabled();

  await secondRoom.fill("Kitchen");
  await expect(page.getByText("Room name must be unique.")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Continue to main door" })).toBeEnabled();
  await expect.poll(() => patchBodies.length).toBeGreaterThan(0);

  await page.getByRole("button", { name: "Continue to main door" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Mark the main door" })).toBeVisible();

  const finalPatch = patchBodies.at(-1);
  expect(finalPatch).toBeTruthy();
  expect(Object.keys(finalPatch ?? {}).sort()).toEqual(["current_step", "room_names_json"]);
  expect(finalPatch?.current_step).toBe("main-entry");
  expect(finalPatch?.room_names_json).toEqual([
    { room_key: "room_1", source: "detected", raw_id: 1, name: "Hall" },
    { room_key: "room_2", source: "detected", raw_id: 2, name: "Kitchen" },
  ]);
  expect(JSON.stringify(finalPatch)).not.toContain("e.g.");
});

test("Customer wizard uploads a floorplan, polls planner run, and reaches plan validation", async ({ page }) => {
  const plannerRunBodies: Array<Record<string, string>> = [];
  const plannerRunPolls: string[] = [];
  await installUploadApi(page, plannerRunBodies, plannerRunPolls);

  await page.goto(`/cliente-final/plan/${uploadProjectId}`);

  await expect(page.getByRole("heading", { level: 1, name: "Upload the floorplan" })).toBeVisible();
  await page.getByLabel("Floorplan file").setInputFiles({
    name: "floorplan.png",
    mimeType: "image/png",
    buffer: Buffer.from(
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAACklEQVR4nGMAAQAABQABDQottAAAAABJRU5ErkJggg==",
      "base64",
    ),
  });
  await expect(page.getByText("floorplan.png")).toBeVisible();
  await page.getByRole("button", { name: "Upload and continue" }).click();

  await expect(page.getByRole("heading", { level: 2, name: "Analyzing floorplan." })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "Validate the detected plan" })).toBeVisible();
  await expect(page.getByText("Does the detected plan match your home?")).toBeVisible();
  expect(plannerRunBodies).toEqual([{ floorplan_upload_id: "upload-upload" }]);
  expect(plannerRunPolls).toEqual(["run-upload", "run-upload"]);
});

test("Recommended kit shows Outdoor device labels in the browser", async ({ page }) => {
  await installRecommendedKitApi(page);

  await page.goto(`/cliente-final/plan/${recommendedKitProjectId}`);

  await expect(page.getByRole("heading", { level: 1, name: "Review the recommended kit" })).toBeVisible();
  await expect(page.getByText("Magnetic Outdoor")).toBeVisible();
});

test("Customer checkout stops at the self-serve pre-submit step", async ({ page }) => {
  const checkoutSessionRequests: string[] = [];
  await installPricedProjectApi(page, {
    projectId: selfServeCheckoutProjectId,
    entryContext: "self_serve",
    checkoutSessionRequests,
  });

  await page.goto(`/cliente-final/plan/${selfServeCheckoutProjectId}`);

  await expect(page.getByRole("heading", { level: 1, name: "Confirm the price" })).toBeVisible();
  await expect(page.getByText("Alarm panel x 1")).toBeVisible();
  await page.getByRole("button", { name: "Continue to checkout" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Checkout details" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: "Demo checkout" })).toBeVisible();
  await expect(page.getByLabel("Full name")).toBeVisible();
  await expect(page.getByLabel("Service address")).toBeVisible();
  expect(checkoutSessionRequests).toEqual([]);
});

test("Seller wizard prices the recommended kit and creates a sales-only checkout link", async ({ page }) => {
  const salesCheckoutRequests: string[] = [];
  const checkoutSessionRequests: string[] = [];
  await page.addInitScript(() => {
    window.localStorage.setItem(
      "floorplan_sales_actor",
      JSON.stringify({ role: "sales", email: "seller@example.test" }),
    );
  });
  await installPricedProjectApi(page, {
    projectId: salesProjectId,
    entryContext: "assisted_sales",
    salesCheckoutRequests,
    checkoutSessionRequests,
  });

  await page.goto(`/vendedor-alarmas/plan/${salesProjectId}`);

  await expect(page.getByRole("heading", { level: 1, name: "Confirm the price" })).toBeVisible();
  await expect(page.getByText("Alarm panel x 1")).toBeVisible();
  await page.getByRole("button", { name: "Continue to checkout" }).click();
  await expect(page.getByRole("heading", { level: 2, name: "Checkout link" })).toBeVisible();
  await page.getByRole("button", { name: "Create checkout link" }).click();

  await expect(page.getByText(/Checkout link ready:/)).toBeVisible();
  expect(salesCheckoutRequests).toEqual(["snapshot-recommended"]);
  expect(checkoutSessionRequests).toEqual([]);
});

async function installMockApi(page: Page, patchBodies: RoomNamePayload[]) {
  await page.route(`**/api/projects/${projectId}`, async (route) => {
    await route.fulfill({ json: project });
  });

  await page.route(`**/api/projects/${projectId}/review`, async (route) => {
    if (route.request().method() === "PATCH") {
      const body = route.request().postDataJSON() as RoomNamePayload;
      patchBodies.push(body);
      await route.fulfill({ json: reviewFromPayload(body) });
      return;
    }

    await route.fulfill({ json: reviewFromPayload({ room_names_json: [] }) });
  });

  await page.route("**/storage/review/room-naming-bundle.json", async (route) => {
    await route.fulfill({ json: reviewBundle });
  });

  await page.route("**/storage/uploads/floorplan.png", async (route) => {
    await route.fulfill({
      contentType: "image/png",
      body: Buffer.from(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAACklEQVR4nGMAAQAABQABDQottAAAAABJRU5ErkJggg==",
        "base64",
      ),
    });
  });
}

async function installUploadApi(
  page: Page,
  plannerRunBodies: Array<Record<string, string>>,
  plannerRunPolls: string[],
) {
  let projectGets = 0;
  await page.route(`**/api/projects/${uploadProjectId}`, async (route) => {
    projectGets += 1;
    const responseProject = projectGets === 1 ? uploadStartProject : projectGets === 2 ? uploadProcessingProject : uploadedProject;
    await route.fulfill({ json: responseProject });
  });

  await page.route(`**/api/projects/${uploadProjectId}/floorplan-uploads`, async (route) => {
    expect(route.request().method()).toBe("POST");
    await route.fulfill({
      json: {
        floorplan_upload_id: "upload-upload",
        validation_status: "valid",
        original_filename: "floorplan.png",
        file_size_bytes: 1234,
        preview_url: "/storage/uploads/uploaded-floorplan.png",
      },
    });
  });

  await page.route(`**/api/projects/${uploadProjectId}/planner-runs`, async (route) => {
    expect(route.request().method()).toBe("POST");
    plannerRunBodies.push(route.request().postDataJSON() as Record<string, string>);
    await route.fulfill({
      status: 201,
      json: {
        ...uploadProcessingProject.latest_planner_run,
        project_id: uploadProjectId,
        started_at: "2026-06-09T00:00:00Z",
        finished_at: null,
        artifacts: [],
      },
    });
  });

  let plannerRunGets = 0;
  await page.route("**/api/planner-runs/run-upload", async (route) => {
    plannerRunGets += 1;
    plannerRunPolls.push("run-upload");
    await route.fulfill({
      json:
        plannerRunGets === 1
          ? {
              ...uploadProcessingProject.latest_planner_run,
              project_id: uploadProjectId,
              started_at: "2026-06-09T00:00:00Z",
              finished_at: null,
              artifacts: [],
            }
          : {
              ...uploadedProject.latest_planner_run,
              project_id: uploadProjectId,
              started_at: "2026-06-09T00:00:00Z",
              finished_at: "2026-06-09T00:00:02Z",
              artifacts: uploadedProject.available_artifacts,
            },
    });
  });

  await page.route(`**/api/projects/${uploadProjectId}/review`, async (route) => {
    await route.fulfill({
      json: {
        ...reviewFromPayloadForProject({ room_names_json: [] }, uploadProjectId),
        room_candidates: [],
        validation: { blocking_errors: [], warnings: [], checklist: [], approval_allowed: false },
        artifacts: {
          review_bundle_artifact_id: "bundle-upload",
          review_bundle_url: "/storage/review/upload-bundle.json",
          review_preview_url: null,
          approved_artifact_id: null,
          corrected_preview_url: null,
        },
      },
    });
  });

  await page.route("**/storage/review/upload-bundle.json", async (route) => {
    await route.fulfill({ json: reviewBundle });
  });
}

async function installRecommendedKitApi(page: Page) {
  const recommendedKitProject = {
    ...uploadedProject,
    project_id: recommendedKitProjectId,
    status: "diagnosed",
    current_step: "proposals",
    selected_proposal_id: null,
    selected_security_level: null,
  };

  await page.route(`**/api/projects/${recommendedKitProjectId}`, async (route) => {
    await route.fulfill({ json: recommendedKitProject });
  });

  await page.route(`**/api/projects/${recommendedKitProjectId}/proposals`, async (route) => {
    expect(route.request().method()).toBe("POST");
    await route.fulfill({ json: { project_id: recommendedKitProjectId, proposals: [recommendedProposal] } });
  });

  await page.route("**/storage/review/review-bundle.json", async (route) => {
    await route.fulfill({ json: reviewBundle });
  });
}

async function installPricedProjectApi(
  page: Page,
  options: {
    projectId: string;
    entryContext: "self_serve" | "assisted_sales";
    salesCheckoutRequests?: string[];
    checkoutSessionRequests?: string[];
  },
) {
  const pricedProject = {
    ...uploadedProject,
    project_id: options.projectId,
    status: "proposal_ready",
    current_step: "price",
    entry_context: options.entryContext,
    selected_proposal_id: recommendedProposal.proposal_id,
    selected_security_level: "recommended",
  };
  const snapshot = { ...kitPriceSnapshot, project_id: options.projectId };

  await page.route(`**/api/projects/${options.projectId}`, async (route) => {
    await route.fulfill({ json: pricedProject });
  });

  await page.route(`**/api/projects/${options.projectId}/proposals`, async (route) => {
    await route.fulfill({ json: { project_id: options.projectId, proposals: [recommendedProposal] } });
  });

  await page.route(`**/api/projects/${options.projectId}/kit-price-snapshots`, async (route) => {
    expect(route.request().method()).toBe("POST");
    await route.fulfill({ json: snapshot });
  });

  await page.route(`**/api/sales/projects/${options.projectId}/checkout-link`, async (route) => {
    const headers = route.request().headers();
    expect(headers["x-actor-role"]).toBe("sales");
    expect(headers["x-actor-email"]).toBe("seller@example.test");
    options.salesCheckoutRequests?.push(route.request().postDataJSON().kit_price_snapshot_id);
    await route.fulfill({
      json: {
        checkout: {
          checkout_session_id: "checkout-sales",
          project_id: options.projectId,
          kit_price_snapshot_id: snapshot.kit_price_snapshot_id,
          provider: "manual",
          provider_session_id: "manual_checkout-sales",
          checkout_url: "manual://checkout/manual_checkout-sales",
          status: "created",
          amount_cents: snapshot.total_cents,
          currency: snapshot.currency,
          expires_at: snapshot.expires_at,
        },
        delivery: { mode: "link_only", email_status: "not_sent" },
      },
    });
  });

  await page.route("**/api/checkout-sessions", async (route) => {
    options.checkoutSessionRequests?.push(route.request().postData() ?? "");
    await route.fulfill({ status: 500, json: { detail: "Checkout session should not be created in this smoke." } });
  });
}

function reviewFromPayload(body: RoomNamePayload) {
  return reviewFromPayloadForProject(body, projectId);
}

function reviewFromPayloadForProject(body: RoomNamePayload, responseProjectId: string) {
  const names = body.room_names_json ?? [];
  const nameByKey = new Map(names.map((item) => [item.room_key, item.name]));
  const candidates = [
    {
      room_key: "room_1",
      source: "detected",
      raw_id: 1,
      required: true,
      name: nameByKey.get("room_1")?.trim() || null,
    },
    {
      room_key: "room_2",
      source: "detected",
      raw_id: 2,
      required: true,
      name: nameByKey.get("room_2")?.trim() || null,
    },
  ];
  const missing = candidates.filter((candidate) => !candidate.name);
  const duplicate = candidates.every((candidate) => candidate.name?.toLowerCase() === "hall");

  return {
    review_id: "review-1",
    project_id: responseProjectId,
    planner_run_id: "run-1",
    status: "draft",
    main_entry_json: null,
    alarm_panel_location_json: null,
    electric_board_json: null,
    alarm_panel_criteria_json: null,
    room_candidates: candidates,
    room_names_json: names,
    struct_patch_json: [],
    validation: {
      blocking_errors: [
        ...missing.map((candidate) => `Room name is required for ${candidate.room_key}.`),
        ...(duplicate ? ['Duplicate room name "Hall" is used by room_1, room_2.'] : []),
      ],
      warnings: [],
      checklist: [
        {
          id: "room_names_required",
          label: "Required room names",
          ok: missing.length === 0,
          blocks_proposal: true,
        },
        {
          id: "room_names_unique",
          label: "Unique room names",
          ok: !duplicate,
          blocks_proposal: true,
        },
      ],
      field_errors: duplicate
        ? {
            "room_names_json.room_1.name": ["Room name must be unique."],
            "room_names_json.room_2.name": ["Room name must be unique."],
          }
        : {},
      approval_allowed: missing.length === 0 && !duplicate,
    },
    artifacts: {
      review_bundle_artifact_id: "bundle-1",
      review_bundle_url: "/storage/review/room-naming-bundle.json",
      review_preview_url: null,
      approved_artifact_id: null,
      corrected_preview_url: null,
    },
    approved_at: null,
  };
}

async function readRoomPixels(page: Page) {
  const canvas = page.getByLabel("Room naming floorplan");
  await expect.poll(async () => canvas.evaluate((element) => (element as HTMLCanvasElement).width)).toBeGreaterThan(0);
  return canvas.evaluate((element) => {
    const canvasElement = element as HTMLCanvasElement;
    const context = canvasElement.getContext("2d");
    if (!context) throw new Error("Canvas context unavailable.");

    const cellWidth = canvasElement.width / 4;
    const cellHeight = canvasElement.height / 3;
    const sample = (row: number, col: number) => {
      const data = context.getImageData(
        Math.floor(col * cellWidth + cellWidth / 2),
        Math.floor(row * cellHeight + cellHeight / 2),
        1,
        1,
      ).data;
      return [data[0], data[1], data[2]];
    };

    return {
      room1: sample(1, 1),
      room2: sample(2, 1),
    };
  });
}

function pixelDistance(left: number[], right: number[]) {
  return Math.abs(left[0] - right[0]) + Math.abs(left[1] - right[1]) + Math.abs(left[2] - right[2]);
}
