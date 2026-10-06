import client from "./client";

/** GET /admin/escalations → EscalationView[] */
export async function getEscalations() {
  const { data } = await client.get("/admin/escalations");
  return data;
}

/** GET /admin/alerts → AlertView[] (newest first) */
export async function getAlerts() {
  const { data } = await client.get("/admin/alerts");
  return data;
}

/** POST /admin/alerts/{id}/notify → AlertView (status TEAM_NOTIFIED) */
export async function notifyAlert(id) {
  const { data } = await client.post(`/admin/alerts/${id}/notify`);
  return data;
}

/** GET /admin/articles → ArticleView[] */
export async function getArticles() {
  const { data } = await client.get("/admin/articles");
  return data;
}

/** POST /admin/articles (ArticleCreate) → ArticleView */
export async function createArticle(payload) {
  const { data } = await client.post("/admin/articles", payload);
  return data;
}

/** GET /evaluate → EvaluationReport (admin only, lives in the evaluation module) */
export async function runEvaluation() {
  const { data } = await client.get("/evaluate");
  return data;
}
