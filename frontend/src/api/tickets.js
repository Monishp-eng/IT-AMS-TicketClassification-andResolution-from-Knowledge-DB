import client from "./client";

/** POST /tickets {description, app?, error_text?} → TicketView */
export async function createTicket(payload) {
  const { data } = await client.post("/tickets", payload);
  return data;
}

/** GET /tickets → TicketView[] (own tickets for role "user") */
export async function listTickets() {
  const { data } = await client.get("/tickets");
  return data;
}

/** GET /tickets/{id} → TicketView */
export async function getTicket(id) {
  const { data } = await client.get(`/tickets/${id}`);
  return data;
}

/** POST /tickets/{id}/feedback {rating: "up" | "down"} */
export async function sendFeedback(id, rating) {
  const { data } = await client.post(`/tickets/${id}/feedback`, { rating });
  return data;
}
