from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.firefox import GeckoDriverManager
import requests
import time
import re
import os
import urllib.parse

# ===================== 配置 =====================
TARGET_URL = "https://dcon26.mapyourshow.com/8_0/explore/session-tracks.cfm/#/show/cat-sessiontracks|07.%20Optimizing%20High-Speed%20Link%20Design"
SAVE_FOLDER = "./downloaded_pdfs/"
WAIT_TIMEOUT = 10
# ================================================

def init_firefox():
    options = webdriver.FirefoxOptions()
    # 不无头，让你看得见、能登录
    driver = webdriver.Firefox(
        service=Service(GeckoDriverManager().install()),
        options=options
    )
    driver.maximize_window()
    return driver

def get_pdf_url(driver, a_elem):
    """获取 PDF 链接（模仿右键"从链接另存文件为"）"""
    pdf_url = a_elem.get_attribute("href")
    return pdf_url

def download_pdf(pdf_url, save_path, driver):
    try:
        cookies = {c["name"]: c["value"] for c in driver.get_cookies()}
        headers = {
            "User-Agent": driver.execute_script("return navigator.userAgent;"),
            "Referer": TARGET_URL
        }
        r = requests.get(pdf_url, cookies=cookies, headers=headers, stream=True, timeout=30)
        if r.status_code == 200:
            with open(save_path, "wb") as f:
                for chunk in r.iter_content(8192):
                    f.write(chunk)
            print(f"✅ 下载成功：{save_path}")
            return True
        else:
            print(f"❌ 下载失败，状态码：{r.status_code}")
            return False
    except Exception as e:
        print(f"❌ 下载异常：{e}")
        return False

def main():
    driver = init_firefox()
    os.makedirs(SAVE_FOLDER, exist_ok=True)

    try:
        driver.get(TARGET_URL)
        print("=" * 60)
        print("请在 Firefox 里登录，登录完回到这里按 Enter 继续")
        input("按 Enter 开始抓取 >>> ")
        print("开始抓取...\n")

        # 第一层：所有 a.bb-0.color-inherit
        first_links = WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "a.bb-0.color-inherit"))
        )
        print(f"找到 {len(first_links)} 个一级链接")

        for x, a1 in enumerate(first_links, 1):
            try:
                url1 = a1.get_attribute("href")
                title1 = a1.text.strip()
                print(f"\n===== 第 {x} 个会议：{title1} =====")

                # 新标签打开
                driver.execute_script(f"window.open('{url1}')")
                driver.switch_to.window(driver.window_handles[-1])
                time.sleep(2)

                # 找 Handouts
                try:
                    handout_h2 = WebDriverWait(driver, WAIT_TIMEOUT).until(
                        EC.presence_of_element_located(
                            (By.XPATH, '//h2[@class="section-heading" and text()="Handouts"]')
                        )
                    )
                    handout_div = handout_h2.find_element(By.XPATH, "./following-sibling::div[1]")
                    a2_list = handout_div.find_elements(By.XPATH, ".//a")
                except:
                    print(f"第{x}个：无 Handouts，跳过")
                    driver.close()
                    driver.switch_to.window(driver.window_handles[0])
                    continue

                # 遍历每个附件
                for y, a2 in enumerate(a2_list, 1):
                    try:
                        text = a2.text.strip()
                        clean = re.sub(r'[\\/*?:"<>|]', '_', text)[:60]
                        print(f"  {x}-{y}：{clean}")

                        pdf_url = get_pdf_url(driver, a2)
                        if not pdf_url:
                            print(f"  {x}-{y}：未获取到PDF链接")
                            continue

                        filename = f"{x}-{y}-{clean}.pdf"
                        save_path = os.path.join(SAVE_FOLDER, filename)
                        download_pdf(pdf_url, save_path, driver)

                    except Exception as e:
                        print(f"  {x}-{y} 失败：{e}")
                        continue

                driver.close()
                driver.switch_to.window(driver.window_handles[0])

            except Exception as e:
                print(f"第{x}个会议处理失败：{e}")
                if len(driver.window_handles) > 1:
                    driver.close()
                    driver.switch_to.window(driver.window_handles[0])
                continue

        print("\n" + "="*60)
        print("全部抓取完成！文件保存在：" + os.path.abspath(SAVE_FOLDER))

    except Exception as e:
        print(f"整体出错：{e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
