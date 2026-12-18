import unittest
from unittest.mock import Mock, patch
from research_agent.inno.tools.github_requests import public_repository_search


URL = "https://api.github.com/search/repositories?q=AI-Researcher"


class GitHubRepositoryAuthTests(unittest.TestCase):
    def test_placeholder_is_not_sent(self):
        with patch("research_agent.inno.tools.github_requests.requests.get", return_value=Mock(status_code=200)) as get:
            public_repository_search(URL, token="Your_Key")
            self.assertNotIn("Authorization", get.call_args.kwargs["headers"])

    def test_rejected_token_retries_anonymously(self):
        success = Mock(status_code=200)
        with patch("research_agent.inno.tools.github_requests.requests.get",
                   side_effect=[Mock(status_code=401), success]) as get:
            self.assertIs(public_repository_search(URL, token="rejected-test-credential"), success)
            self.assertIn("Authorization", get.call_args_list[0].kwargs["headers"])
            self.assertNotIn("Authorization", get.call_args_list[1].kwargs["headers"])
            self.assertEqual(get.call_count, 2)

    def test_valid_token_is_used_once(self):
        with patch("research_agent.inno.tools.github_requests.requests.get", return_value=Mock(status_code=200)) as get:
            public_repository_search(URL, token="valid-test-credential")
            self.assertIn("Authorization", get.call_args.kwargs["headers"])
            get.assert_called_once()

    def test_does_not_hide_rate_limit(self):
        limited = Mock(status_code=403)
        with patch("research_agent.inno.tools.github_requests.requests.get", return_value=limited) as get:
            self.assertIs(public_repository_search(URL, token="test"), limited)
            get.assert_called_once()

    def test_fallback_cannot_apply_to_private_or_code_endpoints(self):
        with self.assertRaises(ValueError):
            public_repository_search("https://api.github.com/search/code?q=test", token="test")


if __name__ == "__main__":
    unittest.main()
