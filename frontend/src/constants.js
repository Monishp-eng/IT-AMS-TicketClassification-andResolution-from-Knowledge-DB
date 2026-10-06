// Mirrors backend/app/core/config.py APPS and backend/data/categories.json.
// Keep in sync if those change (there is no categories endpoint).
export const APPS = ["HR Portal", "PayFlow Payroll", "OrderHub", "InvenTrack", "ClaimDesk"];

export const CATEGORIES = [
  { category: "Access", team: "IAM Team", subcategories: ["Login failure", "Password reset", "Permission denied"] },
  { category: "Performance", team: "Infrastructure Team", subcategories: ["Slow response", "Timeout"] },
  { category: "Batch Job", team: "Batch Operations Team", subcategories: ["Job failed", "Job delayed"] },
  { category: "Interface", team: "Integration Team", subcategories: ["API error", "File transfer failed"] },
  { category: "Data", team: "Data Support Team", subcategories: ["Incorrect data", "Missing records"] },
];

export const teamFor = (category) => CATEGORIES.find((c) => c.category === category)?.team ?? "—";
export const subcategoriesFor = (category) =>
  CATEGORIES.find((c) => c.category === category)?.subcategories ?? [];

// Must match backend/app/modules/pipeline/draft.py WARNING_PREFIX.
export const WARNING_PREFIX = "Suggested draft - not from the knowledge base. Verify before sending.";

export const ROLE_LABELS = { user: "User", analyst: "Analyst", admin: "Administrator" };

export const REFRESH_MS = 5000;
