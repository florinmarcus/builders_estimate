workspace "builders_estimate" "Estimating and bidding for UK building firms: from a draft take-off to a draft estimate and quote, and a won bid handed to the job budget. Planned: no product code yet." {

    // C4 model (Structurizr DSL). Same story as the context diagram in ARCHITECTURE.md; change both together.

    model {
        estimator = person "Estimator" "Works at an interior fit-out subcontractor; prices tenders; checks every draft."

        claude = softwareSystem "Claude app" "Runs on the firm's own plan. Does all the reading (drawings, spec, bill); no model on our server (rule 6)." "External"
        takeoff = softwareSystem "builders-takeoff" "Sibling repo: draft take-off, quantities in m, m2 and nr from drawings." "External"
        erp = softwareSystem "Firm's ERP / accounts" "Job budget, variations, applications, CIS, VAT. Which ERP is open (ERP trial, W1.1)." "External"

        be = softwareSystem "builders_estimate" "Prices a draft take-off: rate build-ups, supplier quotes, prelims, OH&P. Every estimate and quote is a draft (rule 5)." {
            pricing = container "Pricing engine" "Rate build-ups, waste, packs, labour, prelims, OH&P (built on mock data, W2.6: src/builders_estimate/engine.py)." "Python, plain code"
            rates = container "Rate library" "The firm's own rates and supplier prices; never in git (planned)." "Planned" "Database"
            quote = container "Draft estimate and quote" "Draft xlsx and quote text for the estimator to check; never sent (built on mock data, W2.6: src/builders_estimate/xlsx.py)." "Python, plain code"
            handover = container "Won-bid handover" "Turns a won quote into the ERP's job budget (planned)." "Planned"
        }

        estimator -> claude "Asks; gives drawings, spec, bill"
        claude -> takeoff "Drawings, spec, BoQ"
        takeoff -> pricing "Quantities m, m2, nr"
        claude -> pricing "Asks for a price (planned connector)"
        pricing -> rates "Reads rates"
        pricing -> quote "Writes the draft"
        quote -> estimator "Checked, then sent by the estimator"
        quote -> handover "Won bid"
        handover -> erp "Job budget"
    }

    views {
        systemContext be "Context" {
            include *
            autoLayout lr
        }
        container be "Containers" {
            include *
            autoLayout lr
        }
        styles {
            element "Person" { shape Person background #111111 color #ffffff }
            element "Software System" { background #ffe600 color #111111 }
            element "External" { background #dddddd color #111111 }
            element "Container" { background #2b2b2a color #ffffff }
            element "Planned" { background #8a8a85 color #ffffff }
            element "Database" { shape Cylinder }
        }
    }
}
