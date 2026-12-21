package tests;

import org.testng.Assert;
import org.testng.annotations.Test;
import java.util.List;

public class RagRetrievalTest {

    // Replace with your real retriever endpoint call (e.g., RestAssured/HttpClient)
    private List<String> retrieveTop3DocIds(String query, String tenantId) {
        // Simulated hybrid search (BM25 + dense vector + rerank) returning top 3 doc IDs
        return List.of("policy_v2.pdf#sku-4092", "returns_faq.pdf#p2", "enterprise_terms.pdf#p1");
    }

    @Test(groups = {"rag", "pr-gate"})
    public void verifyExactSkuLandsInTop3() {
        List<String> top3 = retrieveTop3DocIds("Refund window for enterprise SKU-4092", "tenant-a");

        // Recall@3 gate: the exact source document MUST be in the top 3 before the LLM ever runs
        Assert.assertTrue(
            top3.contains("policy_v2.pdf#sku-4092"),
            "RETRIEVAL MISS: policy_v2.pdf#sku-4092 not in top-3! Actual: " + top3
        );
    }
}