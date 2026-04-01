import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

describe("metaso client", () => {
  const originalApiKey = process.env.METASO_API_KEY;

  beforeEach(() => {
    delete process.env.METASO_API_KEY;
  });

  afterEach(() => {
    vi.restoreAllMocks();
    if (originalApiKey) {
      process.env.METASO_API_KEY = originalApiKey;
    } else {
      delete process.env.METASO_API_KEY;
    }
  });

  it("throws a clear error when no API key is configured", async () => {
    const { runMetasoSearch } = await import("../src/metaso-client.js");

    await expect(
      runMetasoSearch({
        query: "OpenClaw",
      }),
    ).rejects.toThrow(
      "web_search (metaso) needs a Metaso API key. Set METASO_API_KEY in the Gateway environment, or configure plugins.entries.metaso.config.webSearch.apiKey.",
    );
  });

  it("calls the Search API with bearer auth and maps webpages into OpenClaw search results", async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      json: async () => ({
        credits: 3,
        total: 33,
        webpages: [
          {
            title: "OpenClaw article",
            link: "https://developer.aliyun.com/article/1709755",
            snippet: "OpenClaw search snippet",
            position: 1,
            date: "2026年01月31日",
            score: "high",
          },
          {
            title: "OpenClaw guide",
            link: "https://developer.aliyun.com/article/1710170",
            snippet: "OpenClaw deployment guide",
            position: 2,
            date: "2026年02月03日",
            score: "high",
          },
        ],
      }),
    }));
    vi.stubGlobal("fetch", fetchMock);

    const { runMetasoSearch } = await import("../src/metaso-client.js");
    const result = await runMetasoSearch({
      query: "OpenClaw",
      count: 2,
      scope: "webpage",
      page: 1,
      cfg: {
        plugins: {
          entries: {
            metaso: {
              config: {
                webSearch: {
                  apiKey: "mk-test-key",
                  baseUrl: "https://metaso.cn",
                },
              },
            },
          },
        },
      } as never,
    });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0]?.[0]).toBe("https://metaso.cn/api/v1/search");
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({
      method: "POST",
      headers: expect.objectContaining({
        Authorization: "Bearer mk-test-key",
        Accept: "application/json",
        "Content-Type": "application/json",
      }),
    });
    expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body))).toEqual({
      q: "OpenClaw",
      scope: "webpage",
      size: 2,
    });

    expect(result).toMatchObject({
      query: "OpenClaw",
      provider: "metaso",
      count: 2,
      total: 33,
      credits: 3,
      results: [
        {
          url: "https://developer.aliyun.com/article/1709755",
          rank: 1,
          source: "developer.aliyun.com",
          published: "2026年01月31日",
          score: "high",
        },
        {
          url: "https://developer.aliyun.com/article/1710170",
          rank: 2,
          source: "developer.aliyun.com",
          published: "2026年02月03日",
          score: "high",
        },
      ],
    });
    expect((result.results as Array<{ title: string; snippet: string }>)[0]?.title).toContain(
      "OpenClaw article",
    );
    expect((result.results as Array<{ title: string; snippet: string }>)[0]?.snippet).toContain(
      "OpenClaw search snippet",
    );
  });

  it("throws when Metaso returns a business error payload", async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      json: async () => ({
        errCode: 1000,
        errMsg: "请求参数错误",
      }),
    }));
    vi.stubGlobal("fetch", fetchMock);

    const { runMetasoSearch } = await import("../src/metaso-client.js");

    await expect(
      runMetasoSearch({
        query: "OpenClaw",
        count: 2,
        page: 2,
        cfg: {
          plugins: {
            entries: {
              metaso: {
                config: {
                  webSearch: {
                    apiKey: "mk-test-key",
                  },
                },
              },
            },
          },
        } as never,
      }),
    ).rejects.toThrow("Metaso Search API error (1000): 请求参数错误");
  });
});
