"""
open_router.py
----------------------
Refactor dari ai_riset_sample.py menjadi class yang reusable dan injectable.
Versi ini menggunakan OpenRouter (bukan Ollama lokal) sebagai backend AI.

Perbedaan utama dari versi Ollama:
- Backend AI sekarang OpenRouter (https://openrouter.ai), lewat endpoint
  OpenAI-compatible /api/v1/chat/completions.
- API key TIDAK di-hardcode. Ambil dari parameter constructor atau
  environment variable OPENROUTER_API_KEY.
- Ditambahkan action generik: klik, baca teks, dan input teks
  (smart_click, smart_read, smart_input), semuanya pakai alur self-healing
  yang sama (DRY -- tidak ada duplikasi logic AI di tiap method).
- Device di-inject via constructor (dependency injection), tidak ada
  hardcode device ID / u2.connect() di module level.
- Return bool/str/None sesuai action (bukan raise exception ke caller).
"""

import json
import logging
import os
import xml.etree.ElementTree as ET
from typing import Any, Dict, Literal, Optional

import requests

logger = logging.getLogger(__name__)

ActionType = Literal["click", "read", "input"]

# ANSI escape codes for coloring terminal output
COLOR_BLUE = "\033[94m"
COLOR_RED = "\033[91m"
COLOR_GREEN = "\033[92m"
COLOR_YELLOW = "\033[93m"
COLOR_MAGENTA = "\033[95m"
COLOR_RESET = "\033[0m"


class SelfHealAutomator:
    """
    AI-powered self-healing automator untuk UI testing Android via uiautomator2.

    Saat selector utama tidak ditemukan, automator akan:
    1. Dump XML hierarchy dari layar saat ini
    2. Bersihkan XML dan kirim ke model AI via OpenRouter
    3. Parse respons AI untuk mendapatkan selector alternatif
    4. Coba jalankan aksi (klik/baca/input) menggunakan selector baru tersebut

    Args:
        uia2_device: Object hasil u2.connect() dari uiautomator2.
        target_package: Package name Android yang sedang dioperasikan,
                        contoh: "com.whatsapp.w4b".
        openrouter_api_key: API key OpenRouter. Kalau None, akan diambil dari
                            environment variable OPENROUTER_API_KEY.
        model_name: Nama model OpenRouter, contoh "openai/gpt-4o-mini",
                    "google/gemini-2.0-flash-001", "anthropic/claude-3.5-haiku".
        site_url: Nilai header HTTP-Referer (opsional, disarankan OpenRouter
                  untuk analytics/rate-limit di dashboard mereka).
        app_name: Nilai header X-Title (opsional, muncul di dashboard OpenRouter).
        element_wait_timeout: Waktu tunggu (detik) saat mencari element UI asli.
        ai_element_wait_timeout: Waktu tunggu (detik) saat mencari element hasil AI.
    """

    DEFAULT_MODEL_NAME: str = "openai/gpt-4o-mini"
    OPENROUTER_URL: str = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(
        self,
        uia2_device: Any,
        target_package: str,
        openrouter_api_key: Optional[str] = None,
        model_name: str = DEFAULT_MODEL_NAME,
        site_url: str = "",
        app_name: str = "self-heal-automator",
        element_wait_timeout: int = 5,
        ai_element_wait_timeout: int = 8,
    ) -> None:
        self._device = uia2_device
        self._target_package = target_package

        api_key = openrouter_api_key or os.environ.get("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError(
                "OpenRouter API key tidak ditemukan. Isi parameter "
                "openrouter_api_key atau set environment variable "
                "OPENROUTER_API_KEY. Ambil key di "
                "https://openrouter.ai/settings/keys"
            )
        self._api_key = api_key
        self._model_name = model_name
        self._site_url = site_url
        self._app_name = app_name
        self._element_wait_timeout = element_wait_timeout
        self._ai_element_wait_timeout = ai_element_wait_timeout

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def smart_click(self, selector: Dict[str, str], task_description: str) -> bool:
        self._check_network_issue()
        logger.info(f"{COLOR_BLUE}[Aksi] Mencoba klik element menggunakan selector asli: {selector}{COLOR_RESET}")
        try:
            element = self._device(**selector)
            if not element.exists(timeout=self._element_wait_timeout):
                raise LookupError("Selector tidak merujuk ke element yang aktif di layar.")
            element.click()
            logger.info(f"{COLOR_GREEN}[Sukses] Klik berhasil dengan selector asli: {selector}{COLOR_RESET}")
            return True
        except Exception as primary_error:
            logger.warning(
                f"{COLOR_RED}[Gagal] Selector asli gagal (Detail: {primary_error}).\n"
                f"         -> Pemicu: '{task_description}'\n"
                f"         -> Memulai Self-Healing via AI...{COLOR_RESET}"
            )
            result = self._attempt_self_healing(task_description, action="click", original_selector=selector)
            return bool(result)

    def smart_read(self, selector: Dict[str, str], task_description: str) -> Optional[str]:
        self._check_network_issue()
        logger.info(f"{COLOR_BLUE}[Aksi] Mencoba membaca teks element menggunakan selector asli: {selector}{COLOR_RESET}")
        try:
            element = self._device(**selector)
            if not element.exists(timeout=self._element_wait_timeout):
                raise LookupError("Selector tidak merujuk ke element yang aktif di layar.")
            text = element.get_text()
            logger.info(f"{COLOR_GREEN}[Sukses] Berhasil membaca teks dengan selector asli: '{text}'{COLOR_RESET}")
            return text
        except Exception as primary_error:
            logger.warning(
                f"{COLOR_RED}[Gagal] Gagal membaca teks element dengan selector asli! (Tidak bisa di-read / Detail: {primary_error}){COLOR_RESET}\n"
                f"{COLOR_YELLOW}         -> Pemicu: '{task_description}'\n"
                f"         -> Memulai Self-Healing via AI...{COLOR_RESET}"
            )
            result = self._attempt_self_healing(task_description, action="read", original_selector=selector)
            return result if isinstance(result, str) else None

    def smart_input(
        self, selector: Dict[str, str], text_to_input: str, task_description: str
    ) -> bool:
        self._check_network_issue()
        logger.info(f"{COLOR_BLUE}[Aksi] Mencoba input teks '{text_to_input}' menggunakan selector asli: {selector}{COLOR_RESET}")
        try:
            element = self._device(**selector)
            if not element.exists(timeout=self._element_wait_timeout):
                raise LookupError("Selector tidak merujuk ke element yang aktif di layar.")
            element.set_text(text_to_input)
            logger.info(f"{COLOR_GREEN}[Sukses] Input teks berhasil dengan selector asli: {selector}{COLOR_RESET}")
            return True
        except Exception as primary_error:
            logger.warning(
                f"{COLOR_RED}[Gagal] Gagal menginput teks ke element dengan selector asli! (Tidak bisa di-input / Detail: {primary_error}){COLOR_RESET}\n"
                f"{COLOR_YELLOW}         -> Pemicu: '{task_description}'\n"
                f"         -> Memulai Self-Healing via AI...{COLOR_RESET}"
            )
            result = self._attempt_self_healing(
                task_description, action="input", original_selector=selector, text_to_input=text_to_input
            )
            return bool(result)

    # Alias untuk kompatibilitas dengan kode lama yang masih memanggil .click()
    def click(self, selector: Dict[str, str], task_description: str) -> bool:
        return self.smart_click(selector, task_description)

    # ------------------------------------------------------------------
    # Internal: alur self-healing generik
    # ------------------------------------------------------------------

    def _check_network_issue(self) -> None:
        """
        Memeriksa apakah terdapat popup peringatan kuota/jaringan seperti
        'You may be out of mobile data' di layar. Jika ditemukan, batalkan proses.
        """
        if self._device(textContains="You may be out of mobile data").exists(timeout=0.5):
            msg = "Device tidak memiliki jaringan yang mumpuni"
            logger.error(f"{COLOR_RED}[Koneksi] {msg} (Terdeteksi popup: 'You may be out of mobile data'){COLOR_RESET}")
            raise ConnectionError(msg)

    def _attempt_self_healing(
        self,
        task_description: str,
        action: ActionType,
        original_selector: Dict[str, str],
        text_to_input: Optional[str] = None,
    ) -> Any:
        current_package = self._device.info.get("currentPackageName", "unknown")
        logger.info(f"{COLOR_MAGENTA}[AI Healer] Package aplikasi saat ini: {current_package}{COLOR_RESET}")

        logger.info(f"{COLOR_MAGENTA}[AI Healer] Mengambil XML layout layar saat ini dari device...{COLOR_RESET}")
        raw_xml = self._device.dump_hierarchy()
        
        logger.info(f"{COLOR_MAGENTA}[AI Healer] Membersihkan XML layout untuk menghemat token...{COLOR_RESET}")
        cleaned_xml = self._clean_xml_hierarchy(raw_xml)

        logger.info(f"{COLOR_MAGENTA}[AI Healer] Mengirim XML layout dan selector asli ke AI ({self._model_name}) untuk mencari selector baru...{COLOR_RESET}")
        ai_raw_response = self._fetch_ai_selector(task_description, original_selector, action, cleaned_xml)
        logger.info(f"{COLOR_MAGENTA}[AI Healer] Respons mentah dari AI: {ai_raw_response}{COLOR_RESET}")

        logger.info(f"{COLOR_MAGENTA}[AI Healer] Menerjemahkan respons AI ke format selector uiautomator2...{COLOR_RESET}")
        ai_selector = self._parse_ai_response(ai_raw_response)
        if not ai_selector:
            logger.error(f"{COLOR_RED}[AI Healer] AI tidak memberikan respons JSON yang valid.{COLOR_RESET}")
            return False if action != "read" else None

        uia2_queries = self._build_uia2_queries(ai_selector)
        if not uia2_queries:
            logger.error(f"{COLOR_RED}[AI Healer] Tidak dapat menerjemahkan saran AI ke bentuk query.{COLOR_RESET}")
            return False if action != "read" else None

        element = None
        successful_query = None

        logger.info(f"{COLOR_MAGENTA}[AI Healer] Mengevaluasi {len(uia2_queries)} alternatif query dari AI secara berurutan...{COLOR_RESET}")
        for query in uia2_queries:
            logger.info(f"{COLOR_MAGENTA}[AI Healer] Mencoba alternatif query: {query}{COLOR_RESET}")
            if "xpath" in query:
                xpath_expr = query["xpath"]
                el = self._device.xpath(xpath_expr)
                if el.exists:
                    element = el
                    successful_query = query
                    logger.info(f"{COLOR_GREEN}[AI Healer] [Ketemu!] Element berhasil dicocokkan dengan XPath: {xpath_expr}{COLOR_RESET}")
                    break
            else:
                el = self._device(**query)
                if el.exists(timeout=1.5):
                    element = el
                    successful_query = query
                    logger.info(f"{COLOR_GREEN}[AI Healer] [Ketemu!] Element berhasil dicocokkan dengan query: {query}{COLOR_RESET}")
                    break

        if element is None:
            logger.error(
                f"{COLOR_RED}[AI Healer] [Gagal Total] Semua alternatif query gagal ditemukan di layar.\n"
                f"             Alternatif yang dicoba: {uia2_queries}{COLOR_RESET}"
            )
            return False if action != "read" else None

        if action == "click":
            logger.info(f"{COLOR_MAGENTA}[AI Healer] Melakukan klik pada element hasil self-healing...{COLOR_RESET}")
            element.click()
            logger.info(f"{COLOR_GREEN}[AI Healer] [Sukses] Self-healing BERHASIL (click)! Via: {successful_query}{COLOR_RESET}")
            return True

        if action == "read":
            logger.info(f"{COLOR_MAGENTA}[AI Healer] Membaca teks dari element hasil self-healing...{COLOR_RESET}")
            text = element.get_text()
            logger.info(f"{COLOR_GREEN}[AI Healer] [Sukses] Self-healing BERHASIL (read)! Via: {successful_query}{COLOR_RESET}")
            return text

        if action == "input":
            logger.info(f"{COLOR_MAGENTA}[AI Healer] Mengisi teks '{text_to_input}' ke element hasil self-healing...{COLOR_RESET}")
            element.set_text(text_to_input or "")
            logger.info(f"{COLOR_GREEN}[AI Healer] [Sukses] Self-healing BERHASIL (input)! Via: {successful_query}{COLOR_RESET}")
            return True

        return False

    def _clean_xml_hierarchy(self, raw_xml: str) -> str:
        """
        Mem-filter XML hierarchy agar hanya berisi node dari target_package.
        Struktur bersarang (nested) dipertahankan secara rekursif agar hubungan
        parent-child antar elemen tetap terlihat oleh AI.
        """
        try:
            root = ET.fromstring(raw_xml)
            cleaned = self._clean_xml_node(root, level=0)
            return (cleaned or "")[:4000] if cleaned else raw_xml[:2000]
        except ET.ParseError as parse_error:
            logger.warning(f"Gagal parse XML: {parse_error}. Menggunakan raw XML (truncated).")
            return raw_xml[:2000]

    def _clean_xml_node(self, node: ET.Element, level: int = 0) -> Optional[str]:
        node_package = node.get("package", "")
        # Jika node ini milik package eksternal, abaikan
        if node_package and node_package != self._target_package:
            return None

        essential_attrs = {
            "resource-id": node.get("resource-id", ""),
            "text": node.get("text", ""),
            "class": node.get("class", ""),
            "content-desc": node.get("content-desc", ""),
        }

        class_name = essential_attrs["class"] or "node"
        
        attr_parts = []
        if essential_attrs["resource-id"]:
            attr_parts.append(f"id='{essential_attrs['resource-id']}'")
        if essential_attrs["text"]:
            attr_parts.append(f"text='{essential_attrs['text']}'")
        if essential_attrs["content-desc"]:
            attr_parts.append(f"desc='{essential_attrs['content-desc']}'")

        child_strings = []
        for child in node:
            child_str = self._clean_xml_node(child, level + 1)
            if child_str:
                child_strings.append(child_str)

        # Jika node ini tidak memiliki atribut esensial dan tidak memiliki child bernilai, skip
        if not attr_parts and not child_strings:
            return None

        attrs_str = " " + " ".join(attr_parts) if attr_parts else ""
        indent = "  " * level

        if child_strings:
            children_joined = "\n".join(child_strings)
            return f"{indent}<{class_name}{attrs_str}>\n{children_joined}\n{indent}</{class_name}>"
        else:
            return f"{indent}<{class_name}{attrs_str} />"


    def _fetch_ai_selector(
        self, error_context: str, original_selector: Dict[str, str], action: str, xml_segment: str
    ) -> str:
        """
        Mengirim request ke OpenRouter (chat completions) dan mendapatkan
        saran selector UI dalam format JSON.

        Returns:
            String JSON respons dari AI, atau "{}" jika request gagal.
        """
        prompt = f"""Find the correct Android UI element to fix: {error_context}.
ACTION REQUESTED: {action}
ORIGINAL FAILED SELECTOR: {original_selector}
XML SEGMENT: {xml_segment}

Respond ONLY with a JSON object using these specific keys:
- "resourceId": (The exact android resource-id)
- "text": (The exact text on the element)
- "className": (The full android class name)
- "description": (The content-desc if available)
- "xpath": (An optional XPath selector if the target element needs to be found using hierarchical relationships, e.g., based on parent/child text or IDs. Otherwise, return an empty string "")

STRICT RULES:
1. Every attribute value MUST be extracted EXACTLY as it appears in the XML SEGMENT.
2. DO NOT hallucinate, guess, or create any attribute values that are not explicitly present in the XML SEGMENT.
3. If an attribute is not present for the selected element in the XML, set its value to an empty string "".
4. Do not use colons in values unless it's part of the resourceId.
5. If the ACTION REQUESTED is 'input', the selected element MUST be an editable text input field (such as `android.widget.EditText` or components that accept text typing). DO NOT select a static label (like `android.widget.TextView`) for input actions.
6. The "xpath" field should be used to construct robust, hierarchical paths if the element cannot be easily targeted by a single flat attribute. For example, if you need an EditText that has a sibling or parent containing a specific text, construct an XPath like: `//android.widget.EditText[..//*[@text='Password']]` or `//android.widget.EditText[.//android.widget.TextView[@text='Password']]`.

Example: {{"resourceId": "com.whatsapp.w4b:id/eula_accept", "text": "AGREE AND CONTINUE", "className": "android.widget.Button", "xpath": "//android.widget.Button[@text='AGREE AND CONTINUE']"}}"""

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        if self._site_url:
            headers["HTTP-Referer"] = self._site_url
        if self._app_name:
            headers["X-Title"] = self._app_name

        payload = {
            "model": self._model_name,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
            "temperature": 0.2,
        }

        try:
            response = requests.post(
                self.OPENROUTER_URL, headers=headers, json=payload, timeout=30
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
        except requests.exceptions.ConnectionError:
            logger.error("Tidak dapat terhubung ke OpenRouter (cek koneksi internet).")
            return "{}"
        except requests.exceptions.Timeout:
            logger.error("Request ke OpenRouter timeout setelah 30 detik.")
            return "{}"
        except requests.exceptions.HTTPError as http_err:
            logger.error(f"OpenRouter mengembalikan error HTTP: {http_err} | {response.text[:300]}")
            return "{}"
        except (KeyError, IndexError) as struct_err:
            logger.error(f"Struktur respons OpenRouter tidak sesuai ekspektasi: {struct_err}")
            return "{}"
        except Exception as exc:
            logger.error(f"Error saat request ke OpenRouter: {exc}")
            return "{}"

    def _parse_ai_response(self, ai_raw_response: str) -> Optional[Dict[str, str]]:
        try:
            parsed = json.loads(ai_raw_response)
            if isinstance(parsed, dict):
                return parsed
            logger.warning(f"Respons AI bukan dict: {type(parsed)}")
            return None
        except json.JSONDecodeError as exc:
            logger.error(f"Gagal parse JSON dari AI: {exc} | raw: {ai_raw_response[:200]}")
            return None

    def _build_uia2_queries(self, ai_response: Dict[str, str]) -> list[Dict[str, str]]:
        """
        Membangun daftar query uiautomator2 dari saran AI sebagai fallback.
        """
        queries = []
        xpath_str = str(ai_response.get("xpath", "")).strip()
        resource_id = str(ai_response.get("resourceId", "")).strip()
        text = str(ai_response.get("text", "")).strip()
        desc = str(ai_response.get("description", "")).strip()
        class_name = str(ai_response.get("className", "")).strip()

        # 0. Coba XPath terlebih dahulu jika disarankan oleh AI (sangat spesifik & memahami hierarki)
        if xpath_str:
            queries.append({"xpath": xpath_str})

        # 1. Coba gabungan semua parameter (resourceId + text + description + className) untuk pencarian paling spesifik
        full_query = {}
        if resource_id:
            full_query["resourceId"] = resource_id
        if text:
            full_query["text"] = text
        if desc:
            full_query["description"] = desc
        if class_name:
            full_query["className"] = class_name
        
        if full_query:
            queries.append(full_query)

        # 2. Coba resourceId saja (jika ada)
        if resource_id:
            queries.append({"resourceId": resource_id})

        # 3. Coba text exact (jika ada)
        if text:
            queries.append({"text": text})

        # 4. Coba description/content-desc exact (jika ada)
        if desc:
            queries.append({"description": desc})

        # 5. Coba textContains (jika ada)
        if text:
            queries.append({"textContains": text})

        # 6. Coba descriptionContains (jika ada)
        if desc:
            queries.append({"descriptionContains": desc})

        # 7. Coba gabungan resourceId + text (jika keduanya ada)
        if resource_id and text:
            queries.append({"resourceId": resource_id, "text": text})

        # 8. Coba className sebagai upaya terakhir jika ada
        if class_name:
            queries.append({"className": class_name})

        return queries