export interface OrderSummary {
  id: number;
  items: number;
  total_cents: number;
}

export class ApiClient {
  constructor(
    private readonly baseUrl: string,
    private token: string,
    private readonly refreshToken: () => Promise<string>,
  ) {}

  /** Sends a request with the bearer token. On a 401 it refreshes the token once and retries. */
  async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    let response = await this.send(path, init);
    if (response.status === 401) {
      this.token = await this.refreshToken();
      response = await this.send(path, init);
    }
    if (!response.ok) {
      throw new Error(`${init.method ?? "GET"} ${path} failed with ${response.status}`);
    }
    return (await response.json()) as T;
  }

  listOrders(): Promise<OrderSummary[]> {
    return this.request("/orders");
  }

  getOrder(id: number): Promise<OrderSummary> {
    return this.request(`/orders/${id}`);
  }

  private send(path: string, init: RequestInit): Promise<Response> {
    return fetch(`${this.baseUrl}${path}`, {
      ...init,
      headers: { ...init.headers, Authorization: `Bearer ${this.token}` },
    });
  }
}
