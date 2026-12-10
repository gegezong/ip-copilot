export interface UsefulLink {
  name: string;
  desc: string;
  url: string;
}

export interface LinkGroup {
  key: string;
  title: string;
  subtitle: string;
  icon: string;
  tone: "green" | "blue" | "amber" | "violet";
  links: UsefulLink[];
}

/** 专利与企业知识产权工作常用站点，供团队快捷跳转。 */
export const usefulLinkGroups: LinkGroup[] = [
  {
    key: "official",
    title: "官方办理与查询",
    subtitle: "国家知识产权局权威入口，办理、检索、缴费一站直达",
    icon: "doc",
    tone: "green",
    links: [
      {
        name: "国家知识产权局",
        desc: "政策公告、专利法规与审查指南",
        url: "https://www.cnipa.gov.cn",
      },
      {
        name: "专利业务办理系统",
        desc: "申请递交、缴费、复审无效在线办理",
        url: "https://cponline.cnipa.gov.cn",
      },
      {
        name: "专利检索及分析系统",
        desc: "官方免费检索（PSS），支持多维分析",
        url: "https://pss-system.cponline.cnipa.gov.cn",
      },
      {
        name: "多国专利审查信息查询",
        desc: "中国及多国专利审查状态查询",
        url: "https://cpquery.cponline.cnipa.gov.cn",
      },
      {
        name: "中国专利公布公告",
        desc: "公布公告文本查询与下载",
        url: "http://epub.cnipa.gov.cn",
      },
      {
        name: "国家知识产权公共服务平台",
        desc: "代理机构公示、数据资源与办事指南",
        url: "https://ggfw.cnipa.gov.cn",
      },
    ],
  },
  {
    key: "search",
    title: "专利检索与分析",
    subtitle: "第三方数据库，查新、竞品监控与专利布局分析",
    icon: "search",
    tone: "blue",
    links: [
      {
        name: "佰腾网",
        desc: "全球专利检索与法律状态查询",
        url: "https://www.baiten.cn",
      },
      {
        name: "智慧芽 PatSnap",
        desc: "全球专利数据库与创新情报",
        url: "https://www.zhihuiya.com",
      },
      {
        name: "incoPat",
        desc: "专利检索、分析与竞争情报",
        url: "https://www.incopat.com",
      },
      {
        name: "Patentics",
        desc: "语义检索与专利分析平台",
        url: "https://www.patentics.com",
      },
      {
        name: "专利之星",
        desc: "免费专利检索与统计分析",
        url: "https://cprs.patentstar.com.cn",
      },
      {
        name: "SOOPAT",
        desc: "专利检索、法律状态与批量下载",
        url: "http://www.soopat.com",
      },
    ],
  },
  {
    key: "overseas",
    title: "海外专利检索",
    subtitle: "主要国家与国际组织官方入口，支撑海外布局",
    icon: "overview",
    tone: "amber",
    links: [
      {
        name: "Google Patents",
        desc: "全球专利全文检索",
        url: "https://patents.google.com",
      },
      {
        name: "WIPO PATENTSCOPE",
        desc: "PCT 国际专利检索",
        url: "https://patentscope.wipo.int",
      },
      {
        name: "Espacenet",
        desc: "欧洲专利局全球专利检索",
        url: "https://worldwide.espacenet.com",
      },
      {
        name: "美国 USPTO",
        desc: "美国专利商标局检索与业务",
        url: "https://www.uspto.gov/patents",
      },
      {
        name: "日本 J-PlatPat",
        desc: "日本特许厅专利检索",
        url: "https://www.j-platpat.inpit.go.jp",
      },
      {
        name: "韩国 KIPRIS",
        desc: "韩国工业产权信息检索",
        url: "https://www.kipris.or.kr",
      },
    ],
  },
  {
    key: "assist",
    title: "企业与辅助工具",
    subtitle: "主体核查、商标版权与日常办公查询",
    icon: "folder",
    tone: "violet",
    links: [
      {
        name: "国家企业信用信息公示系统",
        desc: "企业工商与信用信息查询",
        url: "https://www.gsxt.gov.cn",
      },
      {
        name: "中国商标网",
        desc: "商标注册、公告与状态查询",
        url: "https://sbj.cnipa.gov.cn",
      },
      {
        name: "中国版权保护中心",
        desc: "软件著作权登记与查询",
        url: "https://www.ccopyright.com.cn",
      },
      {
        name: "企查查",
        desc: "企业与知识产权信息聚合查询",
        url: "https://www.qcc.com",
      },
      {
        name: "天眼查",
        desc: "企业关系与工商信息查询",
        url: "https://www.tianyancha.com",
      },
    ],
  },
];
