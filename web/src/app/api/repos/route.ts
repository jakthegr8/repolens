import { proxy } from "../proxy";

export function POST(request: Request): Promise<Response> {
  return proxy(request, "/repos");
}
