import { guard } from "../../guard";
import { proxy } from "../../proxy";

export async function GET(request: Request, { params }: RouteContext<"/api/answers/[id]">): Promise<Response> {
  const { id } = await params;
  // The id becomes part of the API's path, so it is digits or nothing. A foreign host is refused first.
  if (!/^\d+$/.test(id)) return guard(request) ?? Response.json({ detail: "an answer id is digits only" }, { status: 400 });
  return proxy(request, `/answers/${id}`);
}
