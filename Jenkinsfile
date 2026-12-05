pipeline {
    agent any
    environment {
        NAMESPACE = 'idea-validator'
    }
    triggers {
        pollSCM('H/2 * * * *')
        cron('H H * * *')
    }
    options { disableConcurrentBuilds() }
    stages {
        stage('Test') {
            steps {
                script { env.TAG = sh(script: 'git rev-parse HEAD', returnStdout: true).trim() }
                sh 'python -m pip install -r services/api/requirements-dev.txt'
                sh 'PYTHONPATH=services/api pytest services/api/tests -q'
                sh 'PYTHONPATH=services/tool_layer pytest services/tool_layer/tests -q'
                sh 'PYTHONPATH=services/scouts pytest services/scouts/tests -q'
                sh 'python -m pip install -r services/kb/requirements-dev.txt'
                sh 'PYTHONPATH=services/kb pytest services/kb/tests -q'
                sh 'python -m pip install -r services/analyst/requirements.txt'
                sh 'PYTHONPATH=services/analyst pytest services/analyst/tests -q'
                sh 'python -m pip install -r services/orchestrator/requirements-dev.txt'
                sh 'PYTHONPATH=services/orchestrator pytest services/orchestrator/tests -q'
                sh 'python -m pip install -r services/scorer/requirements-dev.txt'
                sh 'PYTHONPATH=services/scorer pytest services/scorer/tests -q'
                sh 'PYTHONPATH=services/model_server pytest services/model_server/tests -q'
                sh 'python -m pip install -r services/agenticops/requirements-dev.txt'
                sh 'PYTHONPATH=services/agenticops pytest services/agenticops/tests -q'
                sh 'python -m pip install -r services/critic/requirements-dev.txt'
                sh 'PYTHONPATH=services/critic pytest services/critic/tests -q'
                sh 'python -m pip install -r services/verdict/requirements.txt'
                sh 'PYTHONPATH=services/verdict:. pytest services/verdict/tests -q'
                sh 'python -m pip install -r services/validators/requirements-dev.txt'
                sh 'PYTHONPATH=services/validators pytest services/validators/tests -q'
                sh 'PYTHONPATH=. pytest jobs/finetune/tests eval/tests scripts/tests services/ui/tests -q'
            }
        }
        stage('Build') {
            steps {
                sh 'docker build -t idea-validator/api:$TAG services/api'
                sh 'docker build -t idea-validator/ui:$TAG services/ui'
                sh 'docker build -t idea-validator/tool-layer:$TAG services/tool_layer'
                sh 'docker build -t idea-validator/scouts:$TAG services/scouts'
                sh 'docker build -t idea-validator/kb:$TAG services/kb'
                sh 'docker build -t idea-validator/analyst:$TAG services/analyst'
                sh 'docker build -t idea-validator/orchestrator:$TAG services/orchestrator'
                sh 'docker build -f services/scorer/Dockerfile -t idea-validator/scorer:$TAG .'
                sh 'docker build -f services/verdict/Dockerfile -t idea-validator/verdict:$TAG .'
                sh 'docker build -t idea-validator/validators:$TAG services/validators'
                sh 'docker build -t idea-validator/agenticops:$TAG services/agenticops'
                sh 'docker build -t idea-validator/critic:$TAG services/critic'
                sh 'docker build -t idea-validator/evaluation:$TAG -f jobs/evaluation/Dockerfile .'
            }
        }
        stage('Manifest validation') {
            steps {
                sh 'kubectl kustomize k8s/base > rendered.yaml'
            }
        }
        stage('Publish images') {
            when { branch 'main' }
            steps {
                sh 'python -m scripts.jenkins_release "${IMAGE_REGISTRY:?Set IMAGE_REGISTRY}" "$TAG" "$BUILD_NUMBER" --push'
            }
        }
        stage('Deploy test') {
            when { branch 'main' }
            steps {
                withCredentials([file(credentialsId: 'idea-validator-test-kubeconfig', variable: 'KUBECONFIG')]) {
                    sh 'kubectl apply -f artifacts/jenkins/platform.yaml'
                    sh 'kubectl -n "$NAMESPACE" rollout status deployment --timeout=5m'
                    sh 'kubectl get --raw "/api/v1/namespaces/$NAMESPACE/services/api:http/proxy/ready" > artifacts/jenkins/ready.json'
                    sh 'python -c \'import json,sys; sys.exit(json.load(open("artifacts/jenkins/ready.json")).get("status") != "ready")\''
                }
            }
        }
        stage('Nightly retrieval evaluation') {
            when { allOf { branch 'main'; triggeredBy 'TimerTrigger' } }
            steps {
                withCredentials([file(credentialsId: 'idea-validator-test-kubeconfig', variable: 'KUBECONFIG')]) {
                    sh 'kubectl apply -f artifacts/jenkins/evaluation.yaml'
                    sh '''job="job/platform-evaluation-$BUILD_NUMBER"
                        result=0
                        kubectl -n "$NAMESPACE" wait --for=condition=Complete "$job" --timeout=10m || result=$?
                        kubectl -n "$NAMESPACE" logs "$job" > artifacts/jenkins/evaluation.log
                        exit "$result"'''
                }
            }
            post { always { archiveArtifacts artifacts: 'artifacts/jenkins/evaluation.log', allowEmptyArchive: true } }
        }
    }
    post {
        failure {
            echo 'Check the failed stage and test-cluster rollout status.'
        }
    }
}
