import type { AxiosInstance, AxiosRequestConfig } from "axios"
import axios from "axios"
import { get, merge } from "lodash-es"
import { getToken } from "@@/utils/local-storage"
import { useUserStore } from "@/pinia/stores/user"

function logout() {
  useUserStore().logout()
  location.reload()
}

function shouldLogoutOnUnauthorized(url?: string) {
  if (!url) return false
  const normalizedUrl = url.replace(/^\//, "")
  const authBypassUrls = ["auth/login", "auth/refresh", "web-auth/login", "web-auth/register"]
  if (authBypassUrls.some(path => normalizedUrl.includes(path))) return false

  // Only force logout when the backend is explicitly rejecting the current
  // authenticated session, not when an unrelated business API fails with 401.
  const forcedLogoutUrls = ["auth/me", "auth/logout"]
  return forcedLogoutUrls.some(path => normalizedUrl.includes(path))
}

function createInstance() {
  const instance = axios.create()

  instance.interceptors.request.use(
    config => config,
    error => Promise.reject(error)
  )

  instance.interceptors.response.use(
    (response) => {
      const apiData = response.data
      const responseType = response.config.responseType

      if (responseType === "blob" || responseType === "arraybuffer") return apiData

      const code = apiData?.code
      if (code === undefined) {
        const message = "Non-standard API response"
        ElMessage.error(message)
        return Promise.reject(new Error(message))
      }

      switch (code) {
        case 200:
        case 0:
          return apiData
        case 401:
          if (shouldLogoutOnUnauthorized(response.config.url)) {
            logout()
            return Promise.reject(new Error("Unauthorized"))
          }
          return Promise.reject(new Error(apiData.message || "Unauthorized"))
        default:
          ElMessage.error(apiData.message || "Error")
          return Promise.reject(new Error(apiData.message || "Error"))
      }
    },
    (error) => {
      const status = get(error, "response.status")
      const message = get(error, "response.data.message")

      switch (status) {
        case 400:
          error.message = message || "Bad request"
          break
        case 401:
          error.message = message || "Unauthorized"
          if (shouldLogoutOnUnauthorized(get(error, "config.url"))) {
            logout()
          }
          break
        case 403:
          error.message = message || "Forbidden"
          break
        case 404:
          error.message = "Request URL not found"
          break
        case 408:
          error.message = "Request timeout"
          break
        case 500:
          error.message = "Internal server error"
          break
        case 501:
          error.message = "Service not implemented"
          break
        case 502:
          error.message = "Bad gateway"
          break
        case 503:
          error.message = "Service unavailable"
          break
        case 504:
          error.message = "Gateway timeout"
          break
        case 505:
          error.message = "HTTP version not supported"
          break
        default:
          error.message = message || error.message || "Request failed"
      }

      ElMessage.error(error.message)
      return Promise.reject(error)
    }
  )

  return instance
}

function createRequest(instance: AxiosInstance) {
  return <T>(config: AxiosRequestConfig): Promise<T> => {
    const token = getToken()

    const defaultConfig: AxiosRequestConfig = {
      baseURL: import.meta.env.VITE_BASE_URL,
      headers: {
        Authorization: token ? `Bearer ${token}` : undefined,
        "Content-Type": "application/json"
      },
      data: {},
      timeout: 5000,
      withCredentials: false
    }

    const mergeConfig = merge(defaultConfig, config)
    return instance(mergeConfig)
  }
}

const instance = createInstance()
export const request = createRequest(instance)
