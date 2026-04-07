import type { RouteRecordRaw } from "vue-router"
import { createRouter } from "vue-router"
import { routerConfig } from "@/router/config"
import { registerNavigationGuard } from "@/router/guard"
import { flatMultiLevelRoutes } from "./helper"

const Layouts = () => import("@/layouts/index.vue")

/**
 * @name 常驻路由
 * @description 除了 redirect/403/404/login 等隐藏页面，其他页面建议设置唯一的 Name 属性
 */
export const constantRoutes: RouteRecordRaw[] = [
  {
    path: "/redirect",
    component: Layouts,
    meta: {
      hidden: true
    },
    children: [
      {
        path: ":path(.*)",
        component: () => import("@/pages/redirect/index.vue")
      }
    ]
  },
  {
    path: "/403",
    component: () => import("@/pages/error/403.vue"),
    meta: {
      hidden: true
    }
  },
  {
    path: "/404",
    component: () => import("@/pages/error/404.vue"),
    meta: {
      hidden: true
    },
    alias: "/:pathMatch(.*)*"
  },
  {
    path: "/login",
    component: () => import("@/pages/login/index.vue"),
    meta: {
      hidden: true
    }
  },
  {
    path: "/",
    component: Layouts,
    redirect: "/dashboard",
    children: [
      {
        path: "dashboard",
        component: () => import("@/pages/dashboard/index.vue"),
        name: "Dashboard",
        meta: {
          title: "首页",
          svgIcon: "dashboard",
          affix: true
        }
      }
    ]
  },
]

/**
 * @name 动态路由
 * @description 用来放置有权限 (Roles 属性) 的路由
 * @description 必须带有唯一的 Name 属性
 */
export const dynamicRoutes: RouteRecordRaw[] = [
  {
    path: "/admin",
    component: Layouts,
    redirect: "/admin/index",
    name: "Admin",
    meta: {
      title: "管理员",
      elIcon: "User",
      roles: ["admin"]
    },
    children: [
      {
        path: "index",
        component: () => import("@/pages/admin/index.vue"),
        name: "AdminIndex",
        meta: {
          title: "管理员"
        }
      }
    ]
  },
  {
    path: "/logs",
    component: Layouts,
    redirect: "/logs/index",
    name: "Logs",
    meta: {
      title: "日志管理",
      elIcon: "Document",
      roles: ["admin"]
    },
    children: [
      {
        path: "index",
        component: () => import("@/pages/logs/index.vue"),
        name: "LogsIndex",
        meta: {
          title: "日志管理"
        }
      }
    ]
  },
  {
    path: "/knowledge",
    component: Layouts,
    redirect: "/knowledge/faq",
    name: "Knowledge",
    meta: {
      title: "知识库管理",
      elIcon: "Reading",
      roles: ["admin"]
    },
    children: [
      {
        path: "faq",
        component: () => import("@/pages/knowledge/faq/index.vue"),
        name: "KnowledgeFaq",
        meta: {
          title: "FAQ 知识库",
          elIcon: "ChatDotRound"
        }
      },
      {
        path: "document",
        component: () => import("@/pages/knowledge/document/index.vue"),
        name: "KnowledgeDocument",
        meta: {
          title: "文档知识库",
          elIcon: "FolderOpened"
        }
      }
    ]
  },
  {
    path: "/web-users",
    component: Layouts,
    redirect: "/web-users/index",
    name: "WebUsers",
    meta: {
      title: "用户管理",
      elIcon: "Avatar",
      roles: ["admin"]
    },
    children: [
      {
        path: "index",
        component: () => import("@/pages/web-users/index.vue"),
        name: "WebUsersIndex",
        meta: {
          title: "用户管理"
        }
      }
    ]
  },
  {
    path: "/api-management",
    component: Layouts,
    redirect: "/api-management/index",
    name: "ApiManagement",
    meta: {
      title: "API Key 管理",
      elIcon: "Key",
      roles: ["admin"]
    },
    children: [
      {
        path: "index",
        component: () => import("@/pages/api-key/index.vue"),
        name: "ApiKeyIndex",
        meta: {
          title: "API Key 管理"
        }
      }
    ]
  }
]

/** 路由实例 */
export const router = createRouter({
  history: routerConfig.history,
  routes: routerConfig.thirdLevelRouteCache ? flatMultiLevelRoutes(constantRoutes) : constantRoutes
})

/** 重置路由 */
export function resetRouter() {
  try {
    // 注意：所有动态路由路由必须带有 Name 属性，否则可能会不能完全重置干净
    router.getRoutes().forEach((route) => {
      const { name, meta } = route
      if (name && meta.roles?.length) {
        router.hasRoute(name) && router.removeRoute(name)
      }
    })
  } catch {
    // 强制刷新浏览器也行，只是交互体验不是很好
    location.reload()
  }
}

// 注册路由导航守卫
registerNavigationGuard(router)
