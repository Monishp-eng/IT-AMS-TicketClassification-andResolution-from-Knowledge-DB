import client from "./client";

/** GET /analyst/queue → AnalystTicketView[] (UNDER_EVALUATION) */
export async function getQueue() {
  const { data } = await client.get("/analyst/queue");
  return data;
}

/**
 * POST /analyst/{id}/approve
 * payload: {final_reply, analyst_feedback, category?, subcategory?, save_as_kb, kb_title?}
 */
export async function approveTicket(id, payload) {
  const { data } = await client.post(`/analyst/${id}/approve`, payload);
  return data;
}
