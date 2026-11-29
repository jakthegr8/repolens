import { guard } from "../../../../guard";
import { proxy } from "../../../../proxy";

export async function GET(
  request: Request,
  { params }: RouteContext<"/api/answers/[id]/chunks/[position]">,
): Promise<Response> {
  const { id, position } = await params;
  // Both become part of the API's path, so they are digits or nothing. A foreign host is refused first.
  if (!/^\d+$/.test(id) || !/^\d+$/.test(position)) {
    return guard(request) ?? Response.json({ detail: "an answer id and a chunk position are digits only" }, { status: 400 });
  }
  return proxy(request, `/answers/${id}/chunks/${position}`);
}
