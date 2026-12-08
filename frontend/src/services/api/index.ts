import { env } from '../../config/env';
import { getSession } from '../session';
import { createHttpClient } from './httpClient';
import type { ApiClient } from './types';

function readToken(): string | null {
  return getSession()?.token ?? null;
}

const httpClient = createHttpClient({ apiBase: env.apiBase, getToken: readToken });
const mockClientPromise: Promise<ApiClient> | null =
  import.meta.env.DEV && env.apiMode === 'mock'
    ? import('../mock/mockClient').then(({ createMockClient }) =>
        createMockClient({ getToken: readToken }),
      )
    : null;

async function withClient<T>(call: (client: ApiClient) => Promise<T>): Promise<T> {
  const client = mockClientPromise ? await mockClientPromise : httpClient;
  return call(client);
}

export const apiClient: ApiClient = {
  listEmployees: () => withClient((client) => client.listEmployees()),
  login: (employeeCode) =>
    withClient((client) => client.login(employeeCode)),
  logout: () => withClient((client) => client.logout()),
  me: () => withClient((client) => client.me()),
  chat: (payload) => withClient((client) => client.chat(payload)),
};

export { ApiError } from './types';
export type { ApiClient } from './types';
