import { proxy } from "../../proxy";

export function GET(request: Request): Promise<Response> {
  return proxy(request, "/repos/current");
}
